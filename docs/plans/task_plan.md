# Task Plan: Streaming API Refactor

## Goal
Implement true token-level streaming for chat API using LangGraph's `astream_events()` with SSE, without HITL code execution in MVP phase.

## Phases

### Phase 1: Core Async Infrastructure
- [ ] 1.1 Make llm_node async (add ainvoke support)
  - File: `graph/nodes.py`
  - Add async version of llm_node, keep sync for backward compat
- [ ] 1.2 Add token granularity test
  - File: `tests/graph/test_token_granularity.py`
  - Verify token events aren't too coarse
- [ ] 1.3 Update graph to support async
  - File: `graph/agent_graph.py`
  - Verify compiled graph works with async nodes

### Phase 2: Streaming Generator with astream_events
- [ ] 2.1 Implement generate_stream with astream_events
  - File: `api/chat.py`
  - Event types: token, tool_start, tool_end, error
  - NO confirmation_needed event (HITL disabled for MVP)
- [ ] 2.2 Add error handling
  - Network errors: retry with backoff
  - LLM errors: return error event, close stream gracefully
  - Client disconnect: detect and cancel LLM generation
- [ ] 2.3 Create single-message stream endpoint
  - POST `/api/chat/stream`
  - Payload: `{message: string, session_id?: string}`

### Phase 3: Multi-turn Conversation Support
- [ ] 3.1 Add multi-message endpoint
  - POST `/api/chat/stream/multi`
  - Payload: `{messages: Message[], session_id?: string}`
  - Prevent duplicate/loss: validate message sequence
- [ ] 3.2 Implement message history validation
  - Check for duplicate message IDs
  - Verify message sequence continuity
  - Handle out-of-order messages gracefully
- [ ] 3.3 Add session state management (optional)
  - Consider langgraph checkpointer for persistence

### Phase 4: Testing & Documentation
- [ ] 4.1 Manual testing scripts
  - Create `test_stream_single.py` for single-message testing
  - Create `test_stream_multi.py` for multi-turn testing
  - Visual token display for real-time verification
- [ ] 4.2 Documentation
  - Update `docs/streaming-events.md` with SSE event types
  - Document error handling strategies
  - Add client integration examples
- [ ] 4.3 Integration verification
  - End-to-end test with real LLM calls
  - Verify token-level streaming quality
  - Test error recovery scenarios

## Key Decisions

1. **HITL Disabled**: Code execution confirmation not included in MVP
2. **Two Endpoints**: Separate single-message and multi-message endpoints
3. **No Checkpointer**: Session state managed in memory (can add persistence later)
4. **LangGraph 1.0.9**: Verified compatible with astream_events
5. **Manual Testing**: Integration tests done manually, not automated

## Technical Notes

### Token Granularity
- Implement test to verify token events are sufficiently granular
- If too coarse, client-side smoothing will be needed

### Error Handling Strategy
- **Network errors**: Exponential backoff retry (max 3 attempts)
- **LLM errors**: Return error event, gracefully close stream
- **Client disconnect**: Detect via connection closure, cancel LLM generation
- **Invalid messages**: Return error event with descriptive message

### Session Management
- Session ID passed in payload
- State maintained in memory
- No persistence in MVP (can add langgraph checkpointer later)

## Current Status
**Phase 0: Planning Complete** - Ready to begin Phase 1 implementation
