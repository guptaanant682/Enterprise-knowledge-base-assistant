from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.orm import Session
from typing import Dict, List
import json
import time
from datetime import datetime

from database import get_db
from models import User, ChatMessage
from auth_utils import verify_token
from services.ai_service import AIService
from services.knowledge_service import KnowledgeService

router = APIRouter()

# Store active WebSocket connections
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, user_id: int):
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(websocket)
        print(f"✅ WebSocket connected for user {user_id}")

    def disconnect(self, websocket: WebSocket, user_id: int):
        if user_id in self.active_connections:
            self.active_connections[user_id].remove(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
        print(f"❌ WebSocket disconnected for user {user_id}")

    async def send_message(self, message: dict, user_id: int):
        """Send message to specific user's connections"""
        if user_id in self.active_connections:
            disconnected = []
            for connection in self.active_connections[user_id]:
                try:
                    await connection.send_json(message)
                except:
                    disconnected.append(connection)
            
            # Clean up disconnected connections
            for connection in disconnected:
                self.disconnect(connection, user_id)

manager = ConnectionManager()

async def get_user_from_token(token: str, db: Session) -> User:
    """Verify token and get user"""
    try:
        payload = verify_token(token)
        user_id = payload.get("sub")
        if not user_id:
            raise Exception("Invalid token")
        
        user = db.query(User).filter(User.id == user_id).first()
        if not user or not user.is_active:
            raise Exception("User not found or inactive")
        
        return user
    except Exception as e:
        raise Exception(f"Authentication failed: {str(e)}")

@router.websocket("/ws/chat")
async def websocket_chat_endpoint(
    websocket: WebSocket,
    token: str = Query(...),
    db: Session = Depends(get_db)
):
    """WebSocket endpoint for real-time chat"""
    user = None
    user_id = None
    
    try:
        # Authenticate user
        user = await get_user_from_token(token, db)
        user_id = user.id
        
        # Connect WebSocket
        await manager.connect(websocket, user_id)
        
        # Send connection confirmation
        await websocket.send_json({
            "type": "connection",
            "status": "connected",
            "message": "WebSocket connection established",
            "user": {
                "id": user.id,
                "name": user.name,
                "email": user.email
            }
        })
        
        # Initialize services
        ai_service = AIService()
        knowledge_service = KnowledgeService(db)
        
        while True:
            # Receive message from client
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            if message_data.get("type") == "chat_message":
                user_message = message_data.get("message", "")
                
                if not user_message.strip():
                    await websocket.send_json({
                        "type": "error",
                        "message": "Empty message"
                    })
                    continue
                
                # Send "typing" indicator
                await websocket.send_json({
                    "type": "status",
                    "status": "processing",
                    "message": "AI is thinking..."
                })
                
                start_time = time.time()
                
                try:
                    # Search for relevant documents (department-filtered)
                    relevant_docs = await knowledge_service.search_documents(
                        user_message,
                        limit=5,
                        department_filter=user.department if user.role != "admin" else None
                    )
                    
                    # Send progress update
                    await websocket.send_json({
                        "type": "status",
                        "status": "generating",
                        "message": f"Found {len(relevant_docs)} relevant documents..."
                    })
                    
                    # Generate AI response
                    response = await ai_service.generate_response(
                        user_message,
                        relevant_docs,
                        user_id=user.id
                    )
                    
                    response_time = time.time() - start_time
                    
                    # Save to database
                    chat_message = ChatMessage(
                        user_id=user.id,
                        message=user_message,
                        response=response["message"],
                        sources=response.get("sources", []),
                        response_time=response_time
                    )
                    
                    db.add(chat_message)
                    db.commit()
                    db.refresh(chat_message)
                    
                    # Send complete response
                    await websocket.send_json({
                        "type": "chat_response",
                        "message": response["message"],
                        "sources": response.get("sources", []),
                        "response_time": round(response_time, 2),
                        "message_id": chat_message.id,
                        "timestamp": datetime.utcnow().isoformat()
                    })
                    
                except Exception as e:
                    print(f"Error processing chat message: {e}")
                    await websocket.send_json({
                        "type": "error",
                        "message": f"Failed to process message: {str(e)}"
                    })
            
            elif message_data.get("type") == "ping":
                # Respond to ping to keep connection alive
                await websocket.send_json({
                    "type": "pong",
                    "timestamp": datetime.utcnow().isoformat()
                })
    
    except WebSocketDisconnect:
        if user_id:
            manager.disconnect(websocket, user_id)
            print(f"User {user_id} disconnected normally")
    
    except Exception as e:
        print(f"WebSocket error: {e}")
        if user_id:
            manager.disconnect(websocket, user_id)
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e)
            })
            await websocket.close(code=1008, reason=str(e))
        except:
            pass

@router.get("/ws/status")
async def websocket_status():
    """Get WebSocket connection status"""
    return {
        "active_connections": len(manager.active_connections),
        "connected_users": list(manager.active_connections.keys())
    }
