import api from "../../api";

export async function fetchIntegrations() {
  const response = await api.get("/api/integrations");
  return response.data;
}

export async function connectProvider(provider, token) {
  const response = await api.post(`/api/integrations/${provider}`, { token });
  return response.data;
}

export async function disconnectProvider(provider) {
  const response = await api.delete(`/api/integrations/${provider}`);
  return response.data;
}

export async function fetchProviderResources(provider) {
  const response = await api.get(`/api/integrations/${provider}/resources`);
  return response.data.resources;
}

export async function importResource(provider, payload) {
  const response = await api.post(`/api/integrations/${provider}/import`, payload);
  return response.data;
}
