import axios from 'axios';
import API_BASE from './config';

export {
  API_BASE_URL,
  launchScan,
  getScanStatus,
  getScanReport,
  listScans,
  getAgentDashboard,
  createAgentSession,
  saveAgentScope,
  sendAgentMessage,
  sendAgentMessageWithContext,
  proposeAgentAction,
  approveAgentAction,
  rejectAgentAction,
  createAgentTerminalSocket,
  createWebSocket,
  darkWebSearch,
  getRuntimeCapabilities,
  lookupCve,
  safeOsintLookup,
  publicMetadataLookup,
} from './nexus';

const client = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
});

const unwrap = (error) => error?.response?.data?.detail || error?.message || 'Request failed';

export const uploadFileArtifact = async (file, onUploadProgress) => {
  const formData = new FormData();
  formData.append('file', file);
  try {
    const { data } = await client.post('/api/files/upload', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
      onUploadProgress,
    });
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const listFileArtifacts = async () => {
  try {
    const { data } = await client.get('/api/files');
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const getFileArtifact = async (fileId) => {
  try {
    const { data } = await client.get(`/api/files/${fileId}`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const getFileMarkdown = async (fileId) => {
  try {
    const { data } = await client.get(`/api/files/${fileId}/markdown`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const getFileSummary = async (fileId) => {
  try {
    const { data } = await client.get(`/api/files/${fileId}/summary`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const reprocessFileArtifact = async (fileId) => {
  try {
    const { data } = await client.post(`/api/files/${fileId}/reprocess`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const deleteFileArtifact = async (fileId) => {
  try {
    const { data } = await client.delete(`/api/files/${fileId}`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};

export const analyzeFileArtifact = async (fileId) => {
  try {
    const { data } = await client.post(`/api/files/${fileId}/analyze`);
    return data;
  } catch (error) {
    throw new Error(unwrap(error));
  }
};
