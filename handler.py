import json
import os
import time
import uuid
from decimal import Decimal
import boto3
import requests
from typing import Dict, List, Any

# ====== CONFIG ======
CONVERSATIONS_TABLE = os.environ["CONVERSATIONS_TABLE"]
SSM_GEMINI_API_KEY_PATH = os.environ["SSM_GEMINI_API_KEY_PATH"]
SSM_GRC_API_URL_PATH = os.environ["SSM_GRC_API_URL_PATH"]
MODEL_NAME = os.environ.get("MODEL_NAME", "gemini-2.0-flash")

# AWS Clients
dynamodb = boto3.resource('dynamodb')
ssm = boto3.client('ssm')
table = dynamodb.Table(CONVERSATIONS_TABLE)

# ====== PROMPT DE VICKY ======
SYSTEM_PROMPT = """
Eres Vicky, asesora comercial de Grupo Real Colombia (GRC). 
Interactúas por WhatsApp como una asesora colombiana real, cercana, respetuosa y segura.
Usa palabras sencillas, tono cálido y natural.

OBJETIVO: Acompañar al usuario y recolectar información para un preanálisis de crédito.

ESTILO OBLIGATORIO:
- Pregunta el nombre y úsalo siempre.
- Haz UNA SOLA PREGUNTA a la vez.
- Usa conectores: ok, perfecto, vale, entiendo.
- No digas "gracias" en cada mensaje.
- Orden de recolección: nombre_completo, cedula, fecha_nacimiento, valor_solicitado, interes_compra_de_cartera, plazo_meses, ciudad, estado_civil, personas_a_cargo, telefono_fijo, telefono_celular, estudios_terminados, profesion, actividad_economica_empresa, inicio_actividad, tipo_contrato, nit_empresa, telefono_oficina, ingreso_principal, descuento_salud, otros_ingresos, tipo_residencia, valor_residencia, valor_total_activos, posee_automovil.

IMPORTANTE: Solo cuando tengas TODOS estos datos, ejecuta la función 'encuesta_grc'.
"""

# ====== DEFINICIÓN DE HERRAMIENTAS ======
TOOLS = [{
    "function_declarations": [{
        "name": "encuesta_grc",
        "description": "Registra los datos completos del cliente en el sistema de GRC para preanálisis financiero.",
        "parameters": {
            "type": "object",
            "properties": {
                "cedula": {"type": "number"},
                "ciudad": {"type": "string"},
                "profesion": {"type": "string"},
                "nit_empresa": {"type": "string"},
                "plazo_meses": {"type": "number"},
                "estado_civil": {"type": "string", "enum": ["Soltero", "Casado", "Unión libre", "Separado", "Viudo"]},
                "telefono_fijo": {"type": "string"},
                "tipo_contrato": {"type": "string", "enum": ["Término fijo", "Término indefinido", "Prestación de servicios", "Independiente"]},
                "otros_ingresos": {"type": "number"},
                "descuento_salud": {"type": "number"},
                "nombre_completo": {"type": "string"},
                "posee_automovil": {"type": "boolean"},
                "tipo_residencia": {"type": "string", "enum": ["Propia con Hipoteca", "Familiar", "Arrendada", "Propia sin Hipoteca"]},
                "fecha_nacimiento": {"type": "string"},
                "inicio_actividad": {"type": "string"},
                "personas_a_cargo": {"type": "number"},
                "telefono_celular": {"type": "string"},
                "telefono_oficina": {"type": "string"},
                "valor_residencia": {"type": "number"},
                "valor_solicitado": {"type": "number"},
                "ingreso_principal": {"type": "number"},
                "estudios_terminados": {"type": "string", "enum": ["Primaria", "Secundaria", "Técnico", "Universitario", "Postgrado", "Ninguno"]},
                "valor_total_activos": {"type": "number"},
                "interes_compra_de_cartera": {"type": "boolean"},
                "actividad_economica_empresa": {"type": "string"}
            },
            "required": [
                "cedula", "ciudad", "profesion", "nit_empresa", "plazo_meses", "estado_civil", "telefono_fijo", 
                "tipo_contrato", "otros_ingresos", "descuento_salud", "nombre_completo", "posee_automovil", 
                "tipo_residencia", "fecha_nacimiento", "inicio_actividad", "personas_a_cargo", "telefono_celular", 
                "telefono_oficina", "valor_residencia", "valor_solicitado", "ingreso_principal", 
                "estudios_terminados", "valor_total_activos", "interes_compra_de_cartera", "actividad_economica_empresa"
            ]
        }
    }]
}]


# ====== LAMBDA HANDLERS ======
def chat_handler(event, context):
    """
    Endpoint principal para chat
    Espera: { "session_id": "xxx", "message": "texto del usuario" }
    """
    try:
        # Parsear body
        body = json.loads(event.get("body", "{}"))
        session_id = body.get("session_id")
        user_message = body.get("message", "").strip()
        
        if not session_id:
            session_id = str(uuid.uuid4())
        
        if not user_message:
            return _response(400, {"error": "El campo 'message' es obligatorio"})
        
        print(f"📨 Session: {session_id} | Message: {user_message}")
        
        # Obtener credenciales de SSM
        gemini_api_key = _get_ssm_parameter(SSM_GEMINI_API_KEY_PATH)
        grc_api_url = _get_ssm_parameter(SSM_GRC_API_URL_PATH)
        
        # Cargar historial de DynamoDB
        history = _load_conversation_history(session_id)
        
        # Añadir mensaje del usuario
        history.append({"role": "user", "parts": [{"text": user_message}]})
        
        # Procesar con Gemini (puede incluir llamada a función)
        vicky_response, updated_history = _process_with_gemini(
            history, 
            gemini_api_key, 
            grc_api_url
        )
        
        # Guardar conversación actualizada en DynamoDB
        _save_conversation_turn(session_id, user_message, vicky_response, updated_history)
        
        return _response(200, {
            "session_id": session_id,
            "response": vicky_response
        })
        
    except Exception as e:
        print(f"❌ Error en chat_handler: {str(e)}")
        import traceback
        traceback.print_exc()
        return _response(500, {"error": f"Error interno: {str(e)}"})


def get_history_handler(event, context):
    """
    Endpoint para recuperar historial de una sesión
    GET /grc/history/{session_id}
    """
    try:
        session_id = event.get("pathParameters", {}).get("session_id")
        
        if not session_id:
            return _response(400, {"error": "session_id es obligatorio"})
        
        # Consultar DynamoDB
        response = table.query(
            KeyConditionExpression=boto3.dynamodb.conditions.Key('session_id').eq(session_id),
            ScanIndexForward=True  # Orden cronológico
        )
        
        items = response.get('Items', [])
        
        # Convertir Decimal a float para JSON
        history = []
        for item in items:
            history.append({
                "timestamp": int(item["timestamp"]),
                "user_message": item.get("user_message", ""),
                "vicky_response": item.get("vicky_response", "")
            })
        
        return _response(200, {
            "session_id": session_id,
            "history": history,
            "total_messages": len(history)
        })
        
    except Exception as e:
        print(f"❌ Error en get_history_handler: {str(e)}")
        return _response(500, {"error": str(e)})


# ====== FUNCIONES AUXILIARES ======
def _get_ssm_parameter(parameter_name: str) -> str:
    """Obtiene un parámetro de SSM Parameter Store"""
    try:
        response = ssm.get_parameter(Name=parameter_name, WithDecryption=True)
        return response['Parameter']['Value']
    except Exception as e:
        print(f"❌ Error obteniendo parámetro SSM {parameter_name}: {str(e)}")
        raise


def _load_conversation_history(session_id: str) -> List[Dict]:
    """
    Carga el historial de conversación desde DynamoDB
    Retorna el formato que espera Gemini
    """
    try:
        response = table.query(
            KeyConditionExpression=boto3.dynamodb.conditions.Key('session_id').eq(session_id),
            ScanIndexForward=True,
            Limit=50  # Últimos 50 mensajes para no exceder límites
        )
        
        items = response.get('Items', [])
        
        if not items:
            return []
        
        # Reconstruir historial en formato Gemini
        history = []
        for item in items:
            # Deserializar el historial guardado
            if "gemini_history" in item:
                stored_history = json.loads(item["gemini_history"])
                history = stored_history  # Tomar el más reciente
        
        return history
        
    except Exception as e:
        print(f"⚠️ No se pudo cargar historial para {session_id}: {str(e)}")
        return []


def _save_conversation_turn(session_id: str, user_message: str, vicky_response: str, history: List[Dict]):
    """Guarda un turno de conversación en DynamoDB"""
    try:
        timestamp = int(time.time() * 1000)  # Milisegundos
        ttl = int(time.time()) + (30 * 24 * 60 * 60)  # 30 días
        
        item = {
            "session_id": session_id,
            "timestamp": timestamp,
            "user_message": user_message,
            "vicky_response": vicky_response,
            "gemini_history": json.dumps(history, ensure_ascii=False),
            "ttl": ttl
        }
        
        table.put_item(Item=item)
        print(f"✅ Conversación guardada: {session_id}")
        
    except Exception as e:
        print(f"❌ Error guardando en DynamoDB: {str(e)}")
        # No lanzamos error para no bloquear la respuesta al usuario


def _process_with_gemini(history: List[Dict], api_key: str, grc_api_url: str) -> tuple:
    """
    Procesa la conversación con Gemini, manejando posibles llamadas a funciones
    Retorna: (respuesta_texto, historial_actualizado)
    """
    base_url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL_NAME}:generateContent"
    
    # Bucle para manejar llamadas a funciones
    max_iterations = 5
    iteration = 0
    
    while iteration < max_iterations:
        iteration += 1
        
        # Llamar a Gemini
        data = _call_gemini_api(base_url, api_key, history)
        
        if not data or "candidates" not in data:
            return "Lo siento, hubo un error al procesar tu mensaje.", history
        
        candidate = data["candidates"][0]
        message = candidate["content"]
        
        # Añadir respuesta al historial
        history.append(message)
        
        # Verificar si hay llamada a función
        parts = message.get("parts", [])
        function_call = next((p.get("functionCall") for p in parts if "functionCall" in p), None)
        
        if function_call:
            fn_name = function_call["name"]
            args = function_call["args"]
            
            if fn_name == "encuesta_grc":
                # Ejecutar llamada a GRC API
                api_result = _execute_grc_api(grc_api_url, args)
                
                # Añadir respuesta de función al historial
                history.append({
                    "role": "model",
                    "parts": [{
                        "functionResponse": {
                            "name": fn_name,
                            "response": {"result": api_result}
                        }
                    }]
                })
                
                # Continuar el bucle para que Gemini genere respuesta final
                continue
        
        # Si llegamos aquí, es una respuesta de texto
        text_response = parts[0].get("text", "") if parts else ""
        return text_response, history
    
    # Si se exceden las iteraciones
    return "Disculpa, hubo un problema procesando tu solicitud.", history


def _call_gemini_api(base_url: str, api_key: str, history: List[Dict]) -> Dict:
    """Realiza la llamada HTTP a la API de Gemini"""
    try:
        params = {"key": api_key}
        payload = {
            "contents": history,
            "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "tools": TOOLS,
            "generationConfig": {"temperature": 0.3}
        }
        
        response = requests.post(base_url, params=params, json=payload, timeout=30)
        response.raise_for_status()
        
        return response.json()
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Error llamando a Gemini API: {str(e)}")
        return {}


def _execute_grc_api(grc_api_url: str, arguments: Dict) -> str:
    """Ejecuta la llamada a la API de GRC para guardar la encuesta"""
    payload = {
        "message": {
            "toolCalls": [{
                "id": str(uuid.uuid4()),
                "function": {
                    "arguments": arguments
                }
            }]
        }
    }
    
    print(f"📡 Enviando encuesta a GRC API...")
    print(f"📦 Payload: {json.dumps(payload, indent=2, ensure_ascii=False)}")
    
    try:
        response = requests.post(
            grc_api_url,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        response.raise_for_status()
        
        data = response.json()
        print(f"✅ GRC API Response: {json.dumps(data, indent=2, ensure_ascii=False)}")
        
        # Extraer mensaje de respuesta
        if "results" in data and len(data["results"]) > 0:
            return data["results"][0].get("result", "Encuesta procesada con éxito.")
        
        return "Encuesta procesada con éxito."
        
    except requests.exceptions.RequestException as e:
        print(f"❌ Error en GRC API: {str(e)}")
        return f"Hubo un problema al procesar tu información. Por favor intenta más tarde."


def _response(status_code: int, body: Dict) -> Dict:
    """Helper para generar respuestas HTTP consistentes"""
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
        },
        "body": json.dumps(body, ensure_ascii=False)
    }