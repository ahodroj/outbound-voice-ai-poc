import asyncio
import os
from typing import Optional
from livekit.api import AccessToken, LiveKitAPI
from ringcentral_client import RingCentralClient

class OutboundCallDispatcher:
    """Orchestrates the entire outbound call flow."""
    
    def __init__(self):
        self.rc_client = RingCentralClient()
        self.lk_api = LiveKitAPI(
            url=os.environ.get('LIVEKIT_URL'),
            api_key=os.environ.get('LIVEKIT_API_KEY'),
            api_secret=os.environ.get('LIVEKIT_API_SECRET')
        )
    
    async def dispatch_outbound_call(self, to_number: str, from_number: str) -> Optional[str]:
        """Place an outbound call and bridge to LiveKit."""
        
        # Step 1: Place RingOut call via RingCentral
        call_info = self.rc_client.place_ringout_call(from_number, to_number)
        call_id = call_info['id']
        
        # Step 2: Wait for call to connect
        await self._wait_for_connection(call_id)
        
        # Step 3: Get telephony session ID from conference
        telephony_session_id = call_info['session']['id']
        
        # Step 4: Create LiveKit room for this call
        room_name = f"call-{call_id}"
        await self.lk_api.room.create(room_name)
        
        # Step 5: Create SIP participant to bridge RingCentral to LiveKit
        sip_participant_uri = f"sip:{room_name}@sip.livekit.cloud"
        self.rc_client.add_sip_participant(telephony_session_id, sip_participant_uri)
        
        # Step 6: Dispatch agent to the room
        agent_token = self._create_agent_token(room_name, to_number)
        await self.lk_api.agent.dispatch(
            room_name=room_name,
            agent_name="nova-outbound-caller",
            metadata={"phone_number": to_number}
        )
        
        print(f"✅ Outbound call dispatched to {to_number} in room {room_name}")
        return room_name
    
    async def _wait_for_connection(self, call_id: str, timeout: int = 30):
        """Wait for RingOut call to connect."""
        for _ in range(timeout):
            status = self.rc_client.get_call_status(call_id)
            if status == "Connected":
                return
            await asyncio.sleep(1)
        raise TimeoutError("Call did not connect in time")
    
    def _create_agent_token(self, room_name: str, phone_number: str) -> str:
        """Create an access token for the agent to join the room."""
        token = AccessToken(
            api_key=os.environ.get('LIVEKIT_API_KEY'),
            api_secret=os.environ.get('LIVEKIT_API_SECRET')
        )
        token.identity = f"agent-{phone_number}"
        token.name = "Nova Sonic AI Agent"
        token.add_grant(room=room_name, can_publish=True, can_subscribe=True)
        return token.to_jwt()
    
    async def cleanup(self, room_name: str, call_id: str):
        """Clean up resources after call ends."""
        await self.lk_api.room.delete(room_name)
        self.rc_client.hangup_call(call_id)
        print(f"🧹 Cleaned up room {room_name} and call {call_id}")