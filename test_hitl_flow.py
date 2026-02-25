#!/usr/bin/env python3
"""
End-to-End Test Script for HITL (Human-in-the-Loop) Streaming API

This script tests the complete HITL flow:
1. Normal streaming response
2. Code execution triggers HITL confirmation
3. User confirms code execution
4. Stream resumes and completes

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


def log_event(event_type: str, data: dict):
    """Log an SSE event."""
    if event_type == "token":
        # Print token content inline
        print(data.get("content", ""), end="", flush=True)
    elif event_type == "thinking":
        print(f"\n{Colors.OKCYAN}🤔 {data.get('content', 'Thinking...')}{Colors.ENDC}")
    elif event_type == "tool_start":
        print(f"\n{Colors.OKBLUE}🔧 Tool started: {data.get('tool', 'unknown')}{Colors.ENDC}")
    elif event_type == "tool_end":
        print(f"\n{Colors.OKGREEN}✅ Tool completed: {data.get('tool', 'unknown')}{Colors.ENDC}")
        if 'output' in data:
            print(f"   Output: {data['output'][:200]}..." if len(str(data['output'])) > 200 else f"   Output: {data['output']}")
    elif event_type == "confirmation_needed":
        print(f"\n{Colors.WARNING}⚠️  CONFIRMATION REQUIRED!{Colors.ENDC}")
        print(f"   Type: {data.get('type', 'unknown')}")
        print(f"   Tool Call ID: {data.get('tool_call_id', 'N/A')}")
        if 'args' in data:
            print(f"   Arguments: {json.dumps(data['args'], indent=2)}")
    elif event_type == "final":
        print(f"\n{Colors.OKGREEN}✨ Final response:{Colors.ENDC}")
        print(f"   {data.get('content', '')}")
    elif event_type == "error":
        print(f"\n{Colors.FAIL}❌ Error: {data.get('error', 'Unknown error')}{Colors.ENDC}")
    elif event_type == "retry":
        print(f"\n{Colors.WARNING}🔄 Retry attempt {data.get('attempt', 0)}, waiting {data.get('wait_seconds', 0)}s...{Colors.ENDC}")


async def test_normal_streaming():
    """Test 1: Normal streaming response without HITL."""
    log_step(1, "Testing normal streaming response (no HITL)")
    
    async with httpx.AsyncClient() as client:
        print(f"{Colors.OKBLUE}📤 Sending request: 'What is 2+2?'{Colors.ENDC}\n")
        
        async with client.stream(
            "POST",
            "http://localhost:8000/api/chat/stream",
            json={"message": "What is 2+2?", "session_id": "test_session_1"},
            timeout=60.0
        ) as response:
            response.raise_for_status()
            
            event_type = None
            async for line in response.aiter_lines():
                if line.startswith("event:"):
                    event_type = line.replace("event:", "").strip()
                elif line.startswith("data:"):
                    try:
                        data = json.loads(line.replace("data:", "").strip())
                        log_event(event_type, data)
                    except json.JSONDecodeError:
                        print(f"{Colors.FAIL}Failed to parse JSON: {line}{Colors.ENDC}")
            
            print(f"\n{Colors.OKGREEN}✅ Test 1 completed!{Colors.ENDC}")


async def test_hitl_flow():
    """Test 2: HITL flow with code execution."""
    log_step(2, "Testing HITL flow with code execution")
    
    confirmation_data = None
    
    async with httpx.AsyncClient() as client:
        # Step 1: Start streaming with code execution request
        print(f"{Colors.OKBLUE}📤 Sending request: 'Execute Python: print(\"Hello from HITL\")'{Colors.ENDC}\n")
        
        async with client.stream(
            "POST",
            "http://localhost:8000/api/chat/stream",
            json={"message": "Execute Python: print('Hello from HITL')", "session_id": "test_session_2"},
            timeout=60.0
        ) as response:
            response.raise_for_status()
            
            event_type = None
            async for line in response.aiter_lines():
                if line.startswith("event:"):
                    event_type = line.replace("event:", "").strip()
                elif line.startswith("data:"):
                    try:
                        data = json.loads(line.replace("data:", "").strip())
                        log_event(event_type, data)
                        
                        # Capture confirmation data
                        if event_type == "confirmation_needed":
                            confirmation_data = data
                            print(f"\n{Colors.WARNING}⏳ Pausing for confirmation...{Colors.ENDC}")
                    except json.JSONDecodeError:
                        print(f"{Colors.FAIL}Failed to parse JSON: {line}{Colors.ENDC}")
        
        # Step 2: Send confirmation if needed
        if confirmation_data:
            print(f"\n{Colors.OKBLUE}📤 Sending confirmation...{Colors.ENDC}")
            
            confirm_response = await client.post(
                "http://localhost:8000/api/execute/confirm",
                json={
                    "tool_call_id": confirmation_data["tool_call_id"],
                    "approved": True,
                    "session_id": "test_session_2"
                }
            )
            
            if confirm_response.status_code == 200:
                result = confirm_response.json()
                print(f"{Colors.OKGREEN}✅ Confirmation {result['status']}: {result['message']}{Colors.ENDC}")
            else:
                print(f"{Colors.FAIL}❌ Confirmation failed: {confirm_response.status_code}{Colors.ENDC}")
                return
            
            # Step 3: Resume stream with confirmation result
            print(f"\n{Colors.OKBLUE}📤 Resuming stream with confirmation result...{Colors.ENDC}\n")
            
            async with client.stream(
                "POST",
                "http://localhost:8000/api/chat/stream",
                json={
                    "message": "Execute Python: print('Hello from HITL')",
                    "session_id": "test_session_2",
                    "confirmation_result": {
                        "tool_call_id": confirmation_data["tool_call_id"],
                        "approved": True
                    }
                },
                timeout=60.0
            ) as response2:
                response2.raise_for_status()
                
                event_type = None
                async for line in response2.aiter_lines():
                    if line.startswith("event:"):
                        event_type = line.replace("event:", "").strip()
                    elif line.startswith("data:"):
                        try:
                            data = json.loads(line.replace("data:", "").strip())
                            log_event(event_type, data)
                        except json.JSONDecodeError:
                            print(f"{Colors.FAIL}Failed to parse JSON: {line}{Colors.ENDC}")
        
        print(f"\n{Colors.OKGREEN}✅ Test 2 (HITL flow) completed!{Colors.ENDC}")


async def main():
    """Main test runner."""
    print(f"\n{Colors.BOLD}{'='*80}{Colors.ENDC}")
    print(f"{Colors.BOLD}  HITL (Human-in-the-Loop) Streaming API Test Suite{Colors.ENDC}")
    print(f"{Colors.BOLD}{'='*80}{Colors.ENDC}\n")
    
    print(f"{Colors.OKCYAN}Make sure the server is running on http://localhost:8000{Colors.ENDC}")
    print(f"{Colors.OKCYAN}Start with: uvicorn main:app --reload\n{Colors.ENDC}")
    
    try:
        # Test 1: Normal streaming
        await test_normal_streaming()
        
        # Test 2: HITL flow
        await test_hitl_flow()
        
        # Summary
        print(f"\n{Colors.BOLD}{'='*80}{Colors.ENDC}")
        print(f"{Colors.OKGREEN}  ✅ All tests passed!{Colors.ENDC}")
        print(f"{Colors.BOLD}{'='*80}{Colors.ENDC}\n")
        
    except Exception as e:
        print(f"\n{Colors.FAIL}❌ Test failed with error: {e}{Colors.ENDC}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
