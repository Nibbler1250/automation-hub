export interface ApiResponse<T> {
  data: T;
  meta: { timestamp: string };
}

class ApiClient {
  private baseUrl = '';

  async request<T>(endpoint: string, options: RequestInit = {}): Promise<ApiResponse<T>> {
    const response = await fetch(`${this.baseUrl}${endpoint}`, {
      credentials: 'include',
      headers: { 'Content-Type': 'application/json', ...options.headers as Record<string, string> },
      ...options,
    });
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: response.statusText }));
      throw error;
    }
    return response.json();
  }

  get<T>(endpoint: string) { return this.request<T>(endpoint); }
  post<T>(endpoint: string, body?: unknown) { return this.request<T>(endpoint, { method: 'POST', body: body ? JSON.stringify(body) : undefined }); }
  patch<T>(endpoint: string, body: unknown) { return this.request<T>(endpoint, { method: 'PATCH', body: JSON.stringify(body) }); }
  delete(endpoint: string) { return this.request(endpoint, { method: 'DELETE' }) as any; }
}

export const api = new ApiClient();
