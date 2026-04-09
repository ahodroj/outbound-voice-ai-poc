import asyncio
import base64
import json
import uuid
from typing import Optional
import boto3
import websockets
from livekit import rtc
from livekit.agents import Plugin, PluginContext

class NovaSonicPlugin(Plugin):
    """Custom LiveKit plugin for Amazon Nova Sonic bidirectional audio streaming."""
    
    def __init__(self, *, model_id: str = "amazon.nova-sonic-v1:0", region: str = "us-east-1"):
        super().__init__()
        self.model_id = model_id
        self.region = region
        self.websocket: Optional[websockets.WebSocketClientProtocol] = None
        self.session_id: Optional[str] = None
        self._audio_queue = asyncio.Queue()
        self._receive_task: Optional[asyncio.Task] = None
        self._closed = False
        
    async def start_session(self, ctx: PluginContext) -> str:
        """Establish WebSocket connection to Nova Sonic and start audio streaming."""
        self.session_id = str(uuid.uuid4())
        ws_url = f"wss://bedrock-runtime.{self.region}.amazonaws.com/model/{self.model_id}/invoke-with-bidirectional-stream"
        
        # Create WebSocket connection with AWS SigV4 authentication
        session = boto3.Session()
        credentials = session.get_credentials()
        auth_header = self._generate_sigv4_auth(ws_url, credentials)
        
        self.websocket = await websockets.connect(
            ws_url,
            extra_headers={"Authorization": auth_header}
        )
        
        # Initialize session with audio configuration
        await self.websocket.send(json.dumps({
            "event": {
                "sessionStart": {
                    "sessionId": self.session_id,
                    "audioConfig": {
                        "sampleRate": 16000,
                        "encoding": "PCM_S16LE",
                        "channels": 1
                    },
                    "responseConfig": {
                        "maxTokens": 2000,
                        "temperature": 0.7,
                        "voiceId": "Matthew"
                    }
                }
            }
        }))
        
        # Start prompt for streaming
        await self.websocket.send(json.dumps({
            "event": {
                "promptStart": {
                    "audioStreaming": True,
                    "textStreaming": True
                }
            }
        }))
        
        self._receive_task = asyncio.create_task(self._receive_audio())
        return self.session_id
    
    async def process_audio(self, ctx: PluginContext, audio_frame: rtc.AudioFrame, **kwargs):
        """Send audio chunk to Nova Sonic via WebSocket."""
        if self.websocket and not self._closed:
            # Convert audio frame to bytes and encode as base64
            audio_bytes = audio_frame.data.tobytes()
            b64_audio = base64.b64encode(audio_bytes).decode('ascii')
            
            await self.websocket.send(json.dumps({
                "event": {
                    "audioInput": {
                        "audio": b64_audio
                    }
                }
            }))
    
    async def _receive_audio(self):
        """Receive and queue audio responses from Nova Sonic."""
        try:
            async for message in self.websocket:
                data = json.loads(message)
                if 'audioOutput' in data.get('event', {}):
                    # Decode base64 audio
                    b64_audio = data['event']['audioOutput']['audio']
                    audio_bytes = base64.b64decode(b64_audio)
                    await self._audio_queue.put(audio_bytes)
                elif 'responseComplete' in data.get('event', {}):
                    break
                elif 'sessionError' in data.get('event', {}):
                    print(f"❌ Nova Sonic error: {data['event']['sessionError']}")
                    break
        except websockets.exceptions.ConnectionClosed:
            pass
        finally:
            await self.cleanup()
    
    async def get_audio_response(self) -> bytes:
        """Retrieve next audio chunk from Nova Sonic."""
        return await self._audio_queue.get()
    
    async def cleanup(self):
        """Close WebSocket connection."""
        self._closed = True
        if self.websocket:
            await self.websocket.close()
        if self._receive_task:
            self._receive_task.cancel()
    
    def _generate_sigv4_auth(self, url: str, credentials) -> str:
        """Generate AWS Signature V4 for WebSocket authentication."""
        # Implementation for AWS SigV4 WebSocket authentication
        # This would use the AWS4Auth library or boto3's built-in signing
        # For brevity, we'll assume the WebSocket URL is pre-signed
        return ""