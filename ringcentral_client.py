import os
import time
from typing import Optional
from ringcentral import SDK

class RingCentralClient:
    """Handles authentication and RingOut call placement with LiveKit bridging."""
    
    def __init__(self):
        self.sdk = SDK(
            os.environ.get('RC_CLIENT_ID'),
            os.environ.get('RC_CLIENT_SECRET'),
            os.environ.get('RC_SERVER_URL', 'https://platform.ringcentral.com')
        )
        self.platform = self.sdk.platform()
        self._authenticate()
    
    def _authenticate(self):
        """Authenticate using JWT Bearer token."""
        try:
            self.platform.login(jwt=os.environ.get('RC_JWT_TOKEN'))
            print("✅ Authenticated with RingCentral")
        except Exception as e:
            print(f"❌ Authentication failed: {e}")
            raise
    
    def place_ringout_call(self, from_number: str, to_number: str) -> dict:
        """Place a two-legged RingOut call and return session info."""
        endpoint = "/restapi/v1.0/account/~/extension/~/ring-out"
        body = {
            "from": {"phoneNumber": from_number},
            "to": {"phoneNumber": to_number},
            "playPrompt": False
        }
        try:
            resp = self.platform.post(endpoint, body)
            json_resp = resp.json()
            print(f"📞 RingOut call initiated: {json_resp.get('id')}")
            return json_resp
        except Exception as e:
            print(f"❌ Failed to place call: {e}")
            raise
    
    def add_sip_participant(self, telephony_session_id: str, sip_uri: str) -> bool:
        """Add a SIP participant (LiveKit bridge) to the conference call."""
        endpoint = f"/restapi/v1.0/account/~/telephony/sessions/{telephony_session_id}/parties/bring-in"
        body = {
            "sipUri": sip_uri,
            "role": "Participant"
        }
        try:
            resp = self.platform.post(endpoint, body)
            print(f"✅ SIP participant added to conference {telephony_session_id}")
            return True
        except Exception as e:
            print(f"❌ Failed to add SIP participant: {e}")
            return False
    
    def get_call_status(self, call_id: str) -> str:
        """Poll RingOut call status."""
        endpoint = f"/restapi/v1.0/account/~/extension/~/ring-out/{call_id}"
        try:
            resp = self.platform.get(endpoint)
            return resp.json().get('status', {}).get('callStatus', 'Unknown')
        except Exception as e:
            print(f"Error getting call status: {e}")
            return "Error"
    
    def hangup_call(self, call_id: str) -> bool:
        """Terminate the RingOut call."""
        endpoint = f"/restapi/v1.0/account/~/extension/~/ring-out/{call_id}"
        try:
            self.platform.delete(endpoint)
            print(f"Call {call_id} terminated")
            return True
        except Exception as e:
            print(f"Failed to hangup call: {e}")
            return False