import axios from 'axios';
import API_BASE from './config';

export const API_BASE_URL = API_BASE;

const client = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
});

const unwrap = (error) => error?.response?.data?.detail || error?.message || 'Request failed';

export const launchScan = async (target, mode, tools) => {
  try {
    const { data } = await client.post('/api/scan', { target, mode, tools });
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const getScanStatus = async (scanId) => {
  try {
    const { data } = await client.get(`/api/scan/${scanId}`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const getScanReport = async (scanId) => {
  try {
    const { data } = await client.get(`/api/scan/${scanId}/report`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const listScans = async () => {
  try {
    const { data } = await client.get('/api/scans');
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const getAgentDashboard = async () => {
  try {
    const { data } = await client.get('/api/agent/dashboard');
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const createAgentSession = async (title = 'Bug bounty session') => {
  try {
    const { data } = await client.post('/api/agent/sessions', { title });
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const saveAgentScope = async (scope) => {
  try {
    const { data } = await client.post('/api/agent/scope', scope);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const sendAgentMessage = async (sessionId, message, scopePolicyId) => {
  try {
    const { data } = await client.post(`/api/agent/sessions/${sessionId}/message`, {
      message,
      scope_policy_id: scopePolicyId || null,
    });
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const sendAgentMessageWithContext = async (sessionId, payload) => {
  try {
    const { data } = await client.post(`/api/agent/sessions/${sessionId}/message`, {
      message: payload.message,
      scope_policy_id: payload.scopePolicyId || null,
      strategy: payload.strategy || 'standard',
      vector: payload.vector || 'web',
      target_uri: payload.targetUri || null,
      file_ids: payload.fileIds || [],
      operator_name: payload.operatorName || null,
      agent_name: payload.agentName || null,
    });
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const proposeAgentAction = async (sessionId, action) => {
  try {
    const { data } = await client.post(`/api/agent/sessions/${sessionId}/actions`, action);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const approveAgentAction = async (actionId) => {
  try {
    const { data } = await client.post(`/api/agent/actions/${actionId}/approve`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const rejectAgentAction = async (actionId) => {
  try {
    const { data } = await client.post(`/api/agent/actions/${actionId}/reject`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const createAgentTerminalSocket = (runner, onMessage) => {
  const url = new URL(API_BASE_URL);
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  const socket = new WebSocket(`${url.origin}/ws/agent/terminal/${runner}`);
  socket.onmessage = (event) => onMessage(event.data);
  return socket;
};

export const createWebSocket = (scanId, onMessage) => {
  const url = new URL(API_BASE_URL);
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  const socket = new WebSocket(`${url.origin}/ws/${scanId}`);
  socket.onmessage = (event) => {
    try {
      onMessage(JSON.parse(event.data));
    } catch {
      onMessage({ event: 'error', message: 'Invalid WebSocket payload', progress: 0 });
    }
  };
  return socket;
};

export const darkWebSearch = async (query) => {
  try {
    const { data } = await client.get(`/ai/darkweb-search?q=${encodeURIComponent(query)}`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const getRuntimeCapabilities = async () => {
  try {
    const { data } = await client.get('/api/runtime/capabilities');
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const lookupCve = async (query) => {
  try {
    const { data } = await client.get(`/api/intel/cve?q=${encodeURIComponent(query)}`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const safeOsintLookup = async (query) => {
  try {
    const { data } = await client.get(`/api/intel/osint?q=${encodeURIComponent(query)}`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const publicMetadataLookup = async (query) => {
  try {
    const { data } = await client.get(`/api/intel/metadata?q=${encodeURIComponent(query)}`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};
