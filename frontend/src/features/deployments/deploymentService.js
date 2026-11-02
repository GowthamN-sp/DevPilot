import api from "../../api";

export async function syncDeployments() {
  const { data } = await api.post("/api/deployments/sync");
  return data;
}

export async function getDeployments() {
  const { data } = await api.get("/api/deployments");
  return data;
}

export async function getDeployment(id) {
  const { data } = await api.get(`/api/deployments/${id}`);
  return data;
}
