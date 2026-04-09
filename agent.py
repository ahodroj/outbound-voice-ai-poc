import asyncio
import os
from typing import Optional
from livekit import agents, rtc
from livekit.agents import AgentSession, AutoSubscribe, JobContext, WorkerOptions, cli
from livekit.plugins import turn_detector
from nova_sonic_plugin import NovaSonicPlugin

# Initialize Nova Sonic plugin
nova_plugin = NovaSonicPlugin(region=os.environ.get("AWS_REGION", "us-east-1"))

@agents.rtc_session(agent_name="nova-outbound-caller")
async def entrypoint(ctx: JobContext):
    """Main agent entrypoint - handles outbound call setup and conversation."""
    
    # Step 1: Connect to the LiveKit room
    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
    
    # Step 2: Get participant info (SIP participant for outbound call)
    participant = ctx.room.participants[ctx.room.local_participant.sid]
    phone_number = participant.attributes.get("sip.phoneNumber", "")
    print(f"📞 Outbound call to {phone_number} connected")
    
    # Step 3: Initialize AgentSession with voice pipeline
    session = AgentSession(
        vad=turn_detector.E2ETurnDetector(),
        allow_interruptions=True,
    )
    
    # Step 4: Start Nova Sonic streaming session
    await nova_plugin.start_session(ctx)
    
    # Step 5: Define audio processing callback
    async def process_audio_frame(frame: rtc.AudioFrame):
        """Forward user audio to Nova Sonic."""
        await nova_plugin.process_audio(ctx, frame)
    
    # Step 6: Stream user audio to Nova Sonic
    session.on("user_audio_frame", process_audio_frame)
    
    # Step 7: Stream AI responses back to call
    async def stream_ai_responses():
        """Send Nova Sonic's audio responses back to the phone call."""
        while True:
            try:
                audio_chunk = await nova_plugin.get_audio_response()
                # Create audio frame and publish to room
                frame = rtc.AudioFrame(
                    data=audio_chunk,
                    sample_rate=16000,
                    num_channels=1,
                    samples_per_channel=len(audio_chunk) // 2
                )
                await session.publish_audio(frame)
            except asyncio.CancelledError:
                break
            except Exception as e:
                print(f"Error streaming AI response: {e}")
    
    # Step 8: Run both tasks concurrently
    response_task = asyncio.create_task(stream_ai_responses())
    
    try:
        # Keep agent running until call ends
        await session.wait()
    finally:
        response_task.cancel()
        await nova_plugin.cleanup()

if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint))