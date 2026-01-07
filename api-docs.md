# 📡 API de Vicky - Documentación

## 🌐 Base URL
```
https://YOUR_API_ID.execute-api.us-east-1.amazonaws.com/dev
```

---

## 🔵 Endpoints

### 1. Enviar Mensaje

**POST** `/grc/chat`

Envía un mensaje a Vicky y obtiene una respuesta.

#### Request Body
```json
{
  "session_id": "user-123",
  "message": "Hola, quiero un crédito"
}
```

| Campo | Tipo | Requerido | Descripción |
|-------|------|-----------|-------------|
| `session_id` | string | ✅ | Identificador único del usuario/conversación |
| `message` | string | ✅ | Mensaje del usuario |

#### Response
```json
{
  "session_id": "user-123",
  "response": "¡Hola! Soy Vicky de Grupo Real Colombia. ¿Cuál es tu nombre completo?"
}
```

#### Ejemplo con cURL
```bash
curl -X POST https://YOUR_API_URL/dev/grc/chat \
  -H "Content-Type: application/json" \
  -d '{
    "session_id": "user-123",
    "message": "Hola"
  }'
```

#### Ejemplo con JavaScript
```javascript
const response = await fetch('https://YOUR_API_URL/dev/grc/chat', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    session_id: 'user-123',
    message: 'Hola'
  })
});

const data = await response.json();
console.log(data.response);
```

---

### 2. Obtener Historial

**GET** `/grc/history/{session_id}`

Recupera el historial completo de una conversación.

#### URL Parameters
| Parámetro | Tipo | Requerido | Descripción |
|-----------|------|-----------|-------------|
| `session_id` | string | ✅ | ID de la sesión a consultar |

#### Response
```json
{
  "session_id": "user-123",
  "total_messages": 5,
  "history": [
    {
      "timestamp": 1704470400000,
      "user_message": "Hola",
      "vicky_response": "¡Hola! Soy Vicky..."
    },
    {
      "timestamp": 1704470460000,
      "user_message": "Juan Pérez",
      "vicky_response": "Perfecto Juan, ¿cuál es tu cédula?"
    }
  ]
}
```

#### Ejemplo con cURL
```bash
curl https://YOUR_API_URL/dev/grc/history/user-123
```

#### Ejemplo con JavaScript
```javascript
const response = await fetch('https://YOUR_API_URL/dev/grc/history/user-123');
const data = await response.json();

console.log(`Total mensajes: ${data.total_messages}`);
data.history.forEach(msg => {
  console.log(`Usuario: ${msg.user_message}`);
  console.log(`Vicky: ${msg.vicky_response}`);
});
```

---

## ⚠️ Errores

### Códigos de Estado HTTP

| Código | Descripción |
|--------|-------------|
| `200` | ✅ Solicitud exitosa |
| `400` | ❌ Parámetros inválidos o faltantes |
| `500` | ❌ Error interno del servidor |

### Ejemplo de Error
```json
{
  "error": "El campo 'message' es obligatorio"
}
```

---

## 🔄 Flujo de Conversación

1. **Inicio**: Cliente envía primer mensaje con un `session_id` único
2. **Recolección**: Vicky hace preguntas para recolectar 25 campos
3. **Envío**: Al completar datos, se envían automáticamente a GRC
4. **Cierre**: Vicky confirma recepción y finaliza

---

## 💡 Buenas Prácticas

✅ **Usa un `session_id` único por usuario** (ej: número de teléfono, UUID)  
✅ **Mantén el mismo `session_id`** durante toda la conversación  
✅ **Maneja timeouts** (la API puede tardar hasta 29 segundos)  
✅ **Valida respuestas** antes de mostrarlas al usuario  

---

## 📊 Límites

- **Timeout máximo**: 29 segundos
- **Tamaño máximo del mensaje**: No especificado (recomendado < 1000 caracteres)
- **TTL de conversaciones**: 30 días en DynamoDB

---

## 🔐 Seguridad

- ✅ CORS habilitado para todos los orígenes (`*`)
- ⚠️ **No hay autenticación** - Considera agregar API Key para producción
- ✅ Datos sensibles guardados en AWS SSM Parameter Store

---

## 🧪 Testing

### Test Rápido
```bash
# Reemplaza YOUR_API_URL con tu URL real
curl -X POST https://YOUR_API_URL/dev/grc/chat \
  -H "Content-Type: application/json" \
  -d '{"session_id":"test-001","message":"Hola"}'
```

**Respuesta esperada**: Mensaje de bienvenida de Vicky