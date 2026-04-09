#!/usr/bin/env python3
import asyncio
import os
from dispatcher import OutboundCallDispatcher

async def main():
    """Entry point for the outbound AI call system."""
    
    # Configuration from environment
    CALLER_NUMBER = os.environ.get('CALLER_NUMBER')
    RECIPIENT_NUMBER = os.environ.get('RECIPIENT_NUMBER')
    
    if not CALLER_NUMBER or not RECIPIENT_NUMBER:
        print("❌ CALLER_NUMBER and RECIPIENT_NUMBER must be set in .env")
        return
    
    dispatcher = OutboundCallDispatcher()
    
    try:
        # Dispatch the outbound AI call
        room_name = await dispatcher.dispatch_outbound_call(
            to_number=RECIPIENT_NUMBER,
            from_number=CALLER_NUMBER
        )
        
        print(f"🎙️ AI conversation in progress. Press Ctrl+C to end...")
        
        # Keep the main process running
        while True:
            await asyncio.sleep(1)
            
    except KeyboardInterrupt:
        print("\n🛑 Shutting down...")
        # Cleanup will be handled by the dispatcher's context manager
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())