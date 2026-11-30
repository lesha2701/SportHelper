import { apiRequest } from "./client";

export interface SportOption {
  name: string;
  enabled: boolean;
}

export const listSports = () => apiRequest<string[]>("/api/sports", { silent: true });
export const listAdminSports = () => apiRequest<SportOption[]>("/api/admin/sports", { silent: true });
export const saveAdminSports = (enabled: string[]) =>
  apiRequest<SportOption[]>("/api/admin/sports", { method: "PUT", body: { enabled }, silent: true });
