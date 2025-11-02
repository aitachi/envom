# Changelog - Enterprise Operations Management System

## Version 2.0.0 - WebSocket Upgrade (2025-01-02)

### Major Changes

#### 1. MCP Protocol WebSocket Upgrade
- **Migrated from TCP Socket to WebSocket**: Upgraded the MCP (Modular Control Protocol) server from traditional TCP socket to WebSocket protocol
- **Enhanced Real-time Communication**: Improved bidirectional communication with lower latency
- **Better Scalability**: WebSocket provides better support for multiple concurrent connections
- **Improved Compatibility**: WebSocket is more firewall-friendly and works better with modern infrastructure

#### 2. Codebase Optimization
- **Removed External References**: Cleaned up all references to third-party models and services
- **Updated Analysis Engine**: Migrated to DeepAnalysis-32B for intelligent analysis
- **Standardized Naming**: Renamed all LLM-related components to Analysis-related names
  - `LLM_CONFIG` → `ANALYSIS_CONFIG`
  - `LLMScheduler` → `AnalysisScheduler`
  - `call_llm()` → `call_analysis_api()`
  - Model: `Qwen3-32B-AWQ` → `DeepAnalysis-32B`

#### 3. Project Information Updates
- **Author**: Aitachi
- **Contact**: 44158892@qq.com
- **Role**: Full-stack Developer
- Added author headers to all Python files
- Updated Project.md with comprehensive project information

#### 4. Dependency Management
- Created `requirements.txt` with all project dependencies
- Specified versions for better reproducibility
- Added WebSocket support libraries

### Technical Improvements

#### WebSocket Implementation
```python
# Before (TCP Socket)
async with asyncio.start_server(handle_client, host, port) as server:
    await server.serve_forever()

# After (WebSocket)
async with serve(self.handle_websocket, host, port):
    await asyncio.Future()
```

#### Configuration Changes
```python
# Before
LLM_CONFIG = {
    'model_name': 'Qwen3-32B-AWQ'
}

# After
ANALYSIS_CONFIG = {
    'model_name': 'DeepAnalysis-32B'
}
```

### Files Modified (39 total)
- Core MCP files: `mcp_server.py`, `mcp_protocol.py`
- Configuration: `config.py`
- Services: All 15+ service modules updated
- Documentation: `Project.md`
- New files: `requirements.txt`

### Upgrade Benefits
1. **Performance**: Reduced connection overhead with persistent WebSocket connections
2. **Real-time**: Better support for real-time bidirectional communication
3. **Scalability**: Easier to scale with modern cloud infrastructure
4. **Maintainability**: Cleaner codebase without external dependencies
5. **Security**: Better authentication and connection management

### Migration Notes
For users upgrading from v1.x:
1. Install new dependencies: `pip install -r requirements.txt`
2. Update client connections to use `ws://` instead of TCP socket
3. Update configuration to use `ANALYSIS_CONFIG` instead of `LLM_CONFIG`

### Author
Aitachi (44158892@qq.com)
