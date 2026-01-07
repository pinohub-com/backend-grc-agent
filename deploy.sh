service: app-grc-gemini-agent

frameworkVersion: '3'

provider:
  name: aws
  runtime: python3.11
  region: us-east-1
  stage: ${opt:stage, 'dev'}
  # NO uses role: porque no tienes permisos IAM
  
  environment:
    CONVERSATIONS_TABLE: ${self:custom.conversationsTable}
    SSM_GEMINI_API_KEY_PATH: /grc/gemini/api-key
    SSM_GRC_API_URL_PATH: /grc/grc/api-url
    MODEL_NAME: gemini-2.0-flash
  
  iam:
    role:
      statements:
        - Effect: Allow
          Action:
            - dynamodb:PutItem
            - dynamodb:GetItem
            - dynamodb:UpdateItem
            - dynamodb:Query
            - dynamodb:Scan
          Resource:
            - "arn:aws:dynamodb:${self:provider.region}:*:table/${self:custom.conversationsTable}"
        
        - Effect: Allow
          Action:
            - ssm:GetParameter
          Resource:
            - "arn:aws:ssm:${self:provider.region}:*:parameter/grc/*"

functions:
  chat:
    handler: handler.chat_handler
    name: app-grc-chat-${self:provider.stage}
    timeout: 60
    memorySize: 512
    events:
      - http:
          path: grc/chat
          method: post
          cors:
            origin: '*'
            headers:
              - Content-Type
              - X-Amz-Date
              - Authorization
              - X-Api-Key
              - X-Amz-Security-Token
            allowCredentials: false
  
  getHistory:
    handler: handler.get_history_handler
    name: app-grc-get-history-${self:provider.stage}
    timeout: 30
    memorySize: 256
    events:
      - http:
          path: grc/history/{session_id}
          method: get
          cors:
            origin: '*'
            headers:
              - Content-Type
              - X-Amz-Date
              - Authorization
              - X-Api-Key
              - X-Amz-Security-Token
            allowCredentials: false

resources:
  Resources:
    ConversationsTable:
      Type: AWS::DynamoDB::Table
      Properties:
        TableName: ${self:custom.conversationsTable}
        BillingMode: PAY_PER_REQUEST
        AttributeDefinitions:
          - AttributeName: session_id
            AttributeType: S
          - AttributeName: timestamp
            AttributeType: N
        KeySchema:
          - AttributeName: session_id
            KeyType: HASH
          - AttributeName: timestamp
            KeyType: RANGE
        TimeToLiveSpecification:
          AttributeName: ttl
          Enabled: true

plugins:
  - serverless-python-requirements

custom:
  conversationsTable: grc-conversations-${self:provider.stage}
  
  pythonRequirements:
    dockerizePip: false
    layer: false
    slim: true
    strip: false
    zip: true