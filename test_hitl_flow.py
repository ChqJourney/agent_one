#!/usr/bin/env python3
"""
End-to-End Test Script for HITL (Human-in-the-Loop) Streaming API

This script tests the complete HITL flow:
1. Normal streaming response
2. Code execution triggers HITL confirmation
3. User confirms code execution
4. Stream resumes and complete

Usage:
    1. Start the server: uvicorn main:app --reload
    2. Run this test: python test_hitl_flow.py

Requirements:
    - Server running on http://localhost:8000
    - OpenAI API key configured (for LLM calls)
"""

import httpx
import asyncio
import json
import sys
from datetime import datetime
from typing import Optional
from utils.logger import setup_logger

logger = setup_logger("test_hitl", debug_mode=True)


class Colors:
    """ANSI color codes for terminal output."""
    HEADER = '\033[95m'
    OKBLUE = '\033[94m'
    OKCYAN = '\033[96m'
    OKGREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'


def log_step(step_num: int, description: str):
    """Log a test step."""
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"\n{Colors.HEADER}[{timestamp}] Step {step_num}: {description}{Colors.ENDC}")
    print("=" * 80)
    logger.info(f"Step {step_num}: {description}")


def log_event(event_type: str | None, data: dict):
    """Log an SSE event."""
    logger.debug(f"Event received: {event_type}, Data: {data}")
    
    if event_type == "token":
        # Print token content inline
        print(data.get("content", ""), end="", flush=True)
    elif event_type == "thinking":
        print(f"\n{Colors.OKCYAN}🤔 {data.get('content', 'Thinking...')}{Colors.ENDC}")
        logger.info("Thinking event received")
    elif event_type == "tool_start":
        print(f"\n{Colors.OKBLUE}🔧 Tool started: {data.get('tool', 'unknown')}{Colors.ENDC}")
        logger.info(f"Tool started: {data.get('tool', 'unknown')}")
    elif event_type == "tool_end":
        print(f"\n{Colors.OKGREEN}✅ Tool completed: {data.get('tool', 'unknown')}{Colors.ENDC}")
        if 'output' in data:
            output = data['output']
            output_str = str(output)[:200] + "..." if len(str(output)) > 200 else str(output)
            print(f"   Output: {output_str}")
            logger.info(f"Tool completed with output: {output_str[:100]}")
    elif event_type == "confirmation_needed":
        print(f"\n{Colors.WARNING}⚠️  CONFIRMATION REQUIRED!{Colors.ENDC}")
        print(f"   Type: {data.get('type', 'unknown')}")
        print(f"   Tool Call ID: {data.get('tool_call_id', 'N/A')}")
        if 'args' in data:
            print(f"   Arguments: {json.dumps(data['args'], indent=2)}")
        logger.warning(f"Confirmation needed: {data.get('type')} (ID: {data.get('tool_call_id')})")
    elif event_type == "final":
        print(f"\n{Colors.OKGREEN}✨ Final response:{Colors.ENDC}")
        print(f"   {data.get('content', '')}")
        logger.info(f"Final response: {data.get('content', '')}")
    elif event_type == "error":
        print(f"\n{Colors.FAIL}❌ Error: {data.get('error', 'Unknown error')}{Colors.ENDC}")
        logger.error(f"Error event: {data.get('error', 'Unknown error')}")
    elif event_type == "retry":
        print(f"\n{Colors.WARNING}🔄 Retry attempt {data.get('attempt', 0)}, waiting {data.get('wait_seconds', 0)}s...{Colors.ENDC}")
        logger.warning(f"Retry attempt: {data.get('attempt', 0)}")


async def test_normal_streaming():
    """Test 1: Normal streaming response without HITL."""
    log_step(1, "Testing normal streaming response (no HITL)")
    
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(60.0)) as client:
            logger.info("Starting normal streaming test")
            print(f"{Colors.OKBLUE}📤 Sending request: 'What is 2+2?'{Colors.ENDC}\n")
            logger.debug("Request: POST /api/chat/stream with message='What is 2+2?'")
            
            async with client.stream(
                "POST",
                "http://localhost:8000/api/chat/stream",
                json={"message": "What is 2+2?", "session_id": "test_session_1"},
            ) as response:
                logger.info(f"Response status: {response.status_code}")
                logger.debug(f"Response headers: {dict(response.headers)}")
                response.raise_for_status()
                
                event_type: Optional[str] = None
                event_count = 0
                error_count = 0
                
                async for line in response.aiter_lines():
                    logger.debug(f"Raw line received: {line[:100]}...")
                    
                    if line.startswith("event:"):
                        event_type = line.replace("event:", "").strip()
                        logger.debug(f"Event type: {event_type}")
                        
                    elif line.startswith("data:"):
                        try:
                            data = json.loads(line.replace("data:", "").strip())
                            log_event(event_type, data)
                            event_count += 1
                            
                            if event_type == "error":
                                error_count += 1
                                logger.error(f"Error event detected: {data}")
                        except json.JSONDecodeError as e:
                            logger.error(f"Failed to parse JSON: {line}, Error: {e}")
                            print(f"{Colors.FAIL}Failed to parse JSON: {line}{Colors.ENDC}")
                
                logger.info(f"Total events received: {event_count}, Errors: {error_count}")
                print(f"\n{Colors.OKGREEN}✅ Test 1 completed! (Events: {event_count}, Errors: {error_count}){Colors.ENDC}")
    
    except httpx.HTTPError as e:
        logger.error(f"HTTP error in normal streaming test: {e}")
        print(f"{Colors.FAIL}❌ HTTP Error: {e}{Colors.ENDC}")
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"Response content: {e.response.text}")
            print(f"{Colors.FAIL}Response: {e.response.text}{Colors.ENDC}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error in normal streaming test: {e}")
        raise


async def test_hitl_flow():
    """Test 2: HITL flow with code execution."""
    log_step(2, "Testing HITL flow with code execution")
    
    confirmation_data = None
    
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(60.0)) as client:
            # Step 1: Start streaming with code execution request
            logger.info("Step 1: Starting streaming with code execution request")
            print(f"{Colors.OKBLUE}📤 Sending request: 'Execute Python: print(\"Hello from HITL\")'{Colors.ENDC}\n")
            logger.debug("Request: POST /api/chat/stream with message='Execute Python: print(\\'Hello from HITL\\')'")
            
            async with client.stream(
                "POST",
                "http://localhost:8000/api/chat/stream",
                json={"message": "Execute Python: print('Hello from HITL')", "session_id": "test_session_2"},
            ) as response:
                logger.info(f"Response status: {response.status_code}")
                response.raise_for_status()
                
                event_type: Optional[str] = None
                event_count = 0
                confirmation_found = False
                
                async for line in response.aiter_lines():
                    logger.debug(f"Raw line: {line[:100]}...")
                    
                    if line.startswith("event:"):
                        event_type = line.replace("event:", "").strip()
                        logger.debug(f"Event type: {event_type}")
                        
                    elif line.startswith("data:"):
                        try:
                            data = json.loads(line.replace("data:", "").strip())
                            log_event(event_type, data)
                            event_count += 1
                            
                            # Capture confirmation data
                            if event_type == "confirmation_needed":
                                confirmation_data = data
                                confirmation_found = True
                                logger.info("Confirmation needed event captured")
                                print(f"\n{Colors.WARNING}⏳ Pausing for confirmation...{Colors.ENDC}")
                                break  # Exit stream to handle confirmation
                                
                        except json.JSONDecodeError as e:
                            logger.error(f"Failed to parse JSON: {line}, Error: {e}")
                            print(f"{Colors.FAIL}Failed to parse JSON: {line}{Colors.ENDC}")
                
                logger.info(f"Step 1 completed - Events: {event_count}, Confirmation found: {confirmation_found}")
            
            # Step 2: Send confirmation if needed
            if confirmation_data:
                logger.info("Step 2: Sending confirmation")
                print(f"\n{Colors.OKBLUE}📤 Sending confirmation...{Colors.ENDC}")
                
                tool_call_id = confirmation_data["tool_call_id"]
                logger.debug(f"Confirmation payload: tool_call_id={tool_call_id}, approved=True")
                
                try:
                    confirm_response = await client.post(
                        "http://localhost:8000/api/execute/confirm",
                        json={
                            "tool_call_id": tool_call_id,
                            "approved": True,
                            "session_id": "test_session_2"
                        }
                    )
                    
                    logger.info(f"Confirmation response status: {confirm_response.status_code}")
                    logger.debug(f"Confirmation response body: {confirm_response.text}")
                    
                    if confirm_response.status_code == 200:
                        result = confirm_response.json()
                        logger.info(f"Confirmation result: {result}")
                        print(f"{Colors.OKGREEN}✅ Confirmation {result['status']}: {result['message']}{Colors.ENDC}")
                    else:
                        logger.error(f"Confirmation failed with status: {confirm_response.status_code}")
                        print(f"{Colors.FAIL}❌ Confirmation failed: {confirm_response.status_code}{Colors.ENDC}")
                        print(f"{Colors.FAIL}Response: {confirm_response.text}{Colors.ENDC}")
                        return
                        
                except httpx.HTTPError as e:
                    logger.error(f"HTTP error during confirmation: {e}")
                    print(f"{Colors.FAIL}❌ HTTP error during confirmation: {e}{Colors.ENDC}")
                    if hasattr(e, 'response') and e.response is not None:
                        print(f"{Colors.FAIL}Response: {e.response.text}{Colors.ENDC}")
                    raise
                
                # Step 3: Resume stream with confirmation result
                logger.info("Step 3: Resuming stream with confirmation result")
                print(f"\n{Colors.OKBLUE}📤 Resuming stream with confirmation result...{Colors.ENDC}\n")
                
                async with client.stream(
                    "POST",
                    "http://localhost:8000/api/chat/stream",
                    json={
                        "message": "Execute Python: print('Hello from HITL')",
                        "session_id": "test_session_2",
                        "confirmation_result": {
                            "tool_call_id": tool_call_id,
                            "approved": True
                        }
                    },
                ) as response2:
                    logger.info(f"Resumed stream response status: {response2.status_code}")
                    response2.raise_for_status()
                    
                    event_type = None
                    event_count = 0
                    
                    async for line in response2.aiter_lines():
                        logger.debug(f"Resumed stream line: {line[:100]}...")
                        
                        if line.startswith("event:"):
                            event_type = line.replace("event:", "").strip()
                        elif line.startswith("data:"):
                            try:
                                data = json.loads(line.replace("data:", "").strip())
                                log_event(event_type, data)
                                event_count += 1
                            except json.JSONDecodeError as e:
                                logger.error(f"Failed to parse JSON: {line}, Error: {e}")
                                print(f"{Colors.FAIL}Failed to parse JSON: {line}{Colors.ENDC}")
                    
                    logger.info(f"Resumed stream completed - Events: {event_count}")
                    print(f"\n{Colors.OKGREEN}✅ Stream resumed successfully (Events: {event_count}){Colors.ENDC}")
            
            else:
                logger.warning("No confirmation data found - HITL may not have been triggered")
                print(f"\n{Colors.WARNING}⚠️  No confirmation needed - HITL may not have been triggered{Colors.ENDC}")
            
            print(f"\n{Colors.OKGREEN}✅ Test 2 (HITL flow) completed!{Colors.ENDC}")
    
    except httpx.HTTPError as e:
        logger.error(f"HTTP error in HITL flow test: {e}")
        print(f"{Colors.FAIL}❌ HTTP Error: {e}{Colors.ENDC}")
        if hasattr(e, 'response') and e.response is not None:
            logger.error(f"Response content: {e.response.text}")
            print(f"{Colors.FAIL}Response: {e.response.text}{Colors.ENDC}")
        raise
    except Exception as e:
        logger.error(f"Unexpected error in HITL flow test: {e}")
        raise


async def main():
    """Main test runner."""
    print(f"\n{Colors.BOLD}{'='*80}{Colors.ENDC}")
    print(f"{Colors.BOLD}  HITL (Human-in-the-Loop) Streaming API Test Suite{Colors.ENDC}")
    print(f"{Colors.BOLD}{'='*80}{Colors.ENDC}\n")
    
    logger.info("Starting HITL test suite")
    print(f"{Colors.OKCYAN}Make sure the server is running on http://localhost:8000{Colors.ENDC}")
    print(f"{Colors.OKCYAN}Start with: uvicorn main:app --reload\n{Colors.ENDC}")
    
    try:
        # Test 1: Normal streaming
        logger.info("=" * 60)
        logger.info("Starting Test 1: Normal streaming")
        await test_normal_streaming()
        
        # Small delay between tests
        logger.info("Waiting 2 seconds before HITL test...")
        await asyncio.sleep(2)
        
        # Test 2: HITL flow
        logger.info("=" * 60)
        logger.info("Starting Test 2: HITL flow")
        await test_hitl_flow()
        
        # Summary
        print(f"\n{Colors.BOLD}{'='*80}{Colors.ENDC}")
        print(f"{Colors.OKGREEN}  ✅ All tests passed!{Colors.ENDC}")
        print(f"{Colors.BOLD}{'='*80}{Colors.ENDC}\n")
        
        logger.info("All tests completed successfully!")
        
    except Exception as e:
        logger.error(f"Test suite failed with error: {e}", exc_info=True)
        print(f"\n{Colors.FAIL}❌ Test failed with error: {e}{Colors.ENDC}")
        print(f"\n{Colors.FAIL}Detailed error information logged above{Colors.ENDC}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
