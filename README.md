# Outbound Voice AI POC (AWS Nova Sonic + LiveKit + RingCentral)

This project is a proof of concept for placing an outbound phone call through RingCentral, bridging the call to LiveKit over SIP, and running a voice AI agent powered by AWS Nova Sonic.

## Architecture Diagram

![Outbound Voice AI architecture flow](functional_flow.png)

## What This POC Does

- Places an outbound call using RingCentral RingOut.
- Creates a LiveKit room for the call.
- Adds a SIP participant to bridge the phone call into LiveKit (`sip:{room_name}@sip.livekit.cloud`).
- Dispatches a LiveKit agent worker (`nova-outbound-caller`) into that room.
- Streams caller audio to Nova Sonic and streams Nova Sonic audio responses back into the call.

## Repository Files

- `main.py`: Starts the outbound call dispatcher process.
- `dispatcher.py`: Orchestrates RingCentral call placement, LiveKit room creation, SIP bridge, and agent dispatch.
- `ringcentral_client.py`: Authenticates to RingCentral and performs RingOut, status checks, SIP bring-in, and hangup.
- `agent.py`: LiveKit agent worker entrypoint and audio pipeline wiring.
- `nova_sonic_plugin.py`: Custom LiveKit plugin for bidirectional Nova Sonic websocket audio streaming.

## High-Level Call Flow

1. `main.py` reads `CALLER_NUMBER` and `RECIPIENT_NUMBER`.
2. `OutboundCallDispatcher.dispatch_outbound_call()` places a RingOut call.
3. It waits until the call status is `Connected`.
4. It creates a LiveKit room named `call-{call_id}`.
5. It adds SIP participant URI `sip:{room_name}@sip.livekit.cloud` to the RingCentral telephony session.
6. It dispatches LiveKit agent `nova-outbound-caller` into the room.
7. `agent.py` connects audio-only, forwards inbound audio to Nova Sonic, and publishes Nova Sonic audio back to the call.

## Prerequisites

- Python 3.10+ (recommended).
- A RingCentral account/app with:
  - JWT auth enabled
  - permission to place RingOut calls
  - permission to bring in SIP participants
- LiveKit Cloud project with API credentials.
- AWS account with Bedrock/Nova Sonic access in your selected region.

## Installation

```bash
python -m venv .venv
source .venv/bin/activate
pip install livekit-agents livekit-api ringcentral boto3 websockets
```

If your environment uses different package names/versions, install the equivalents required by your runtime.

## Environment Variables

Create a `.env` file in the project root with values like:

```bash
# RingCentral
RC_CLIENT_ID=your_ringcentral_client_id
RC_CLIENT_SECRET=your_ringcentral_client_secret
RC_JWT_TOKEN=your_ringcentral_jwt
RC_SERVER_URL=https://platform.ringcentral.com

# LiveKit
LIVEKIT_URL=wss://your-project.livekit.cloud
LIVEKIT_API_KEY=your_livekit_api_key
LIVEKIT_API_SECRET=your_livekit_api_secret

# AWS / Nova Sonic
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your_aws_access_key_id
AWS_SECRET_ACCESS_KEY=your_aws_secret_access_key
# AWS_SESSION_TOKEN=optional_if_using_temporary_credentials

# Call routing
CALLER_NUMBER=+15551234567
RECIPIENT_NUMBER=+15557654321
```

Notes:
- `main.py` requires `CALLER_NUMBER` and `RECIPIENT_NUMBER`.
- `agent.py` defaults `AWS_REGION` to `us-east-1` if not set.
- `ringcentral_client.py` defaults `RC_SERVER_URL` to production RingCentral endpoint.

## Deployment & Running

### 1) Start the LiveKit Agent Worker

```bash
python agent.py dev
```

### 2) Run the Outbound Call Dispatcher (in another terminal)

```bash
python main.py
```

### 3) Configure SIP Trunk (LiveKit Cloud)

Follow LiveKit documentation to set up outbound SIP trunking:

- Create an outbound trunk with your telecom provider credentials.
- Configure dispatch rules to route calls to your agent.
- Ensure SIP URI `sip:{room_name}@sip.livekit.cloud` is accessible.

## Operational Notes

- The dispatched agent name in code is `nova-outbound-caller`; ensure worker and dispatch naming align.
- Room names are generated dynamically as `call-{ringout_call_id}`.
- `main.py` keeps running to maintain process lifetime until interrupted.

## Current POC Limitations

- `nova_sonic_plugin.py` currently returns an empty string from `_generate_sigv4_auth()`.
  - This is a placeholder and must be replaced with valid AWS SigV4 websocket authentication logic (or a valid presigned approach) for Nova Sonic streaming to work.
- Error handling/retry logic is minimal and suitable for proof-of-concept use.

## Troubleshooting

- If call dispatch fails immediately, verify RingCentral JWT/auth values and outbound calling permissions.
- If LiveKit dispatch fails, verify `LIVEKIT_URL`, API key, API secret, and cloud project status.
- If audio does not flow to/from Nova Sonic, verify AWS credentials/region and implement valid SigV4 auth in `nova_sonic_plugin.py`.
- If SIP bridging fails, verify trunk config, dispatch rules, and that `sip:{room_name}@sip.livekit.cloud` is reachable from your telephony setup.

## Next Improvements

- Implement full SigV4 signing for Nova Sonic websocket auth.
- Add structured logging and metrics around call lifecycle events.
- Add cleanup guarantees and reconciliation for partially failed sessions.
- Add integration tests with mocked RingCentral and LiveKit APIs.
