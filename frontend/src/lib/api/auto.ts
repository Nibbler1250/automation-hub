/**
 * API client for the Automation Hub module
 */

import { api, type ApiResponse } from './client';
import type {
	Project,
	Machine,
	Job,
	Source,
	FeedItem,
	AutoHubAutomation,
	AISkill,
	AlertRule,
	AlertHistory,
	DashboardSummary,
	ServiceStatus
} from '$types/auto';

const BASE = '/api/v1/auto';

// ============================================================================
// Dashboard
// ============================================================================

export async function getDashboardSummary(): Promise<ApiResponse<DashboardSummary>> {
	return api.get<DashboardSummary>(`${BASE}/dashboard/summary`);
}

export async function getServicesStatus(): Promise<ApiResponse<ServiceStatus[]>> {
	return api.get<ServiceStatus[]>(`${BASE}/services/status`);
}

// ============================================================================
// Projects
// ============================================================================

export async function getProjects(): Promise<ApiResponse<Project[]>> {
	return api.get<Project[]>(`${BASE}/projects`);
}

export async function getProject(id: number): Promise<ApiResponse<Project>> {
	return api.get<Project>(`${BASE}/projects/${id}`);
}

export async function createProject(data: Partial<Project>): Promise<ApiResponse<Project>> {
	return api.post<Project>(`${BASE}/projects`, data);
}

export async function updateProject(id: number, data: Partial<Project>): Promise<ApiResponse<Project>> {
	return api.patch<Project>(`${BASE}/projects/${id}`, data);
}

export async function deleteProject(id: number): Promise<void> {
	return api.delete(`${BASE}/projects/${id}`);
}

// ============================================================================
// Machines
// ============================================================================

export async function getMachines(): Promise<ApiResponse<Machine[]>> {
	return api.get<Machine[]>(`${BASE}/machines`);
}

export async function getMachine(id: number): Promise<ApiResponse<Machine>> {
	return api.get<Machine>(`${BASE}/machines/${id}`);
}

export async function createMachine(data: Partial<Machine>): Promise<ApiResponse<Machine>> {
	return api.post<Machine>(`${BASE}/machines`, data);
}

export async function updateMachine(id: number, data: Partial<Machine>): Promise<ApiResponse<Machine>> {
	return api.patch<Machine>(`${BASE}/machines/${id}`, data);
}

export async function deleteMachine(id: number): Promise<void> {
	return api.delete(`${BASE}/machines/${id}`);
}

export async function testMachineSsh(id: number): Promise<ApiResponse<{ success: boolean; message: string }>> {
	return api.post<{ success: boolean; message: string }>(`${BASE}/machines/${id}/test-ssh`);
}

export async function scanMachine(id: number): Promise<ApiResponse<{ jobs_found: number; jobs: Job[] }>> {
	return api.post<{ jobs_found: number; jobs: Job[] }>(`${BASE}/machines/${id}/scan`);
}

// ============================================================================
// Jobs
// ============================================================================

export async function getJobs(params?: {
	machine_id?: number;
	project_id?: number;
	job_type?: string;
	status?: string;
}): Promise<ApiResponse<Job[]>> {
	const query = new URLSearchParams();
	if (params?.machine_id) query.set('machine_id', String(params.machine_id));
	if (params?.project_id) query.set('project_id', String(params.project_id));
	if (params?.job_type) query.set('job_type', params.job_type);
	if (params?.status) query.set('status', params.status);
	const qs = query.toString();
	return api.get<Job[]>(`${BASE}/jobs${qs ? '?' + qs : ''}`);
}

export async function getJob(id: number): Promise<ApiResponse<Job>> {
	return api.get<Job>(`${BASE}/jobs/${id}`);
}

export async function createJob(data: Partial<Job>): Promise<ApiResponse<Job>> {
	return api.post<Job>(`${BASE}/jobs`, data);
}

export async function updateJob(id: number, data: Partial<Job>): Promise<ApiResponse<Job>> {
	return api.patch<Job>(`${BASE}/jobs/${id}`, data);
}

export async function deleteJob(id: number): Promise<void> {
	return api.delete(`${BASE}/jobs/${id}`);
}

export async function enableJob(id: number): Promise<ApiResponse<Job>> {
	return api.post<Job>(`${BASE}/jobs/${id}/enable`);
}

export async function disableJob(id: number): Promise<ApiResponse<Job>> {
	return api.post<Job>(`${BASE}/jobs/${id}/disable`);
}

export async function runJob(id: number): Promise<ApiResponse<{ success: boolean; output: string }>> {
	return api.post<{ success: boolean; output: string }>(`${BASE}/jobs/${id}/run`);
}

export async function restartJob(id: number): Promise<ApiResponse<{ success: boolean; message: string }>> {
	return api.post<{ success: boolean; message: string }>(`${BASE}/jobs/${id}/restart`);
}

export async function pingJob(id: number): Promise<ApiResponse<{ success: boolean }>> {
	return api.post<{ success: boolean }>(`${BASE}/jobs/${id}/ping`);
}

export interface JobExecution {
	id: number;
	job_id: number;
	started_at: string;
	finished_at: string | null;
	exit_code: number | null;
	output: string | null;
	duration_ms: number | null;
}

export async function getJobExecutions(id: number, limit = 50): Promise<ApiResponse<JobExecution[]>> {
	return api.get<JobExecution[]>(`${BASE}/jobs/${id}/executions?limit=${limit}`);
}

// ============================================================================
// Sources
// ============================================================================

export async function getSources(): Promise<ApiResponse<Source[]>> {
	return api.get<Source[]>(`${BASE}/sources`);
}

export async function getSource(id: number): Promise<ApiResponse<Source>> {
	return api.get<Source>(`${BASE}/sources/${id}`);
}

export async function createSource(data: Partial<Source>): Promise<ApiResponse<Source>> {
	return api.post<Source>(`${BASE}/sources`, data);
}

export async function updateSource(id: number, data: Partial<Source>): Promise<ApiResponse<Source>> {
	return api.patch<Source>(`${BASE}/sources/${id}`, data);
}

export async function deleteSource(id: number): Promise<void> {
	return api.delete(`${BASE}/sources/${id}`);
}

export async function pollSource(id: number): Promise<ApiResponse<{ items_fetched: number }>> {
	return api.post<{ items_fetched: number }>(`${BASE}/sources/${id}/poll`);
}

export async function enableSource(id: number): Promise<ApiResponse<Source>> {
	return api.post<Source>(`${BASE}/sources/${id}/enable`);
}

export async function disableSource(id: number): Promise<ApiResponse<Source>> {
	return api.post<Source>(`${BASE}/sources/${id}/disable`);
}

// ============================================================================
// Feed
// ============================================================================

export async function getFeedItems(params?: {
	source_id?: number;
	project_id?: number;
	item_type?: string;
	is_read?: boolean;
	is_starred?: boolean;
	limit?: number;
	offset?: number;
}): Promise<ApiResponse<FeedItem[]>> {
	const query = new URLSearchParams();
	if (params?.source_id) query.set('source_id', String(params.source_id));
	if (params?.project_id) query.set('project_id', String(params.project_id));
	if (params?.item_type) query.set('item_type', params.item_type);
	if (params?.is_read !== undefined) query.set('is_read', String(params.is_read));
	if (params?.is_starred !== undefined) query.set('is_starred', String(params.is_starred));
	if (params?.limit) query.set('limit', String(params.limit));
	if (params?.offset) query.set('offset', String(params.offset));
	const qs = query.toString();
	return api.get<FeedItem[]>(`${BASE}/feed${qs ? '?' + qs : ''}`);
}

export async function getFeedItem(id: number): Promise<ApiResponse<FeedItem>> {
	return api.get<FeedItem>(`${BASE}/feed/${id}`);
}

export async function updateFeedItem(id: number, data: Partial<FeedItem>): Promise<ApiResponse<FeedItem>> {
	return api.patch<FeedItem>(`${BASE}/feed/${id}`, data);
}

export async function searchFeed(query: string, limit = 50): Promise<ApiResponse<FeedItem[]>> {
	return api.get<FeedItem[]>(`${BASE}/feed/search?q=${encodeURIComponent(query)}&limit=${limit}`);
}

export async function markFeedRead(ids: number[]): Promise<ApiResponse<{ updated: number }>> {
	return api.post<{ updated: number }>(`${BASE}/feed/mark-read`, { ids });
}

export async function getFeedDigest(hours = 24): Promise<ApiResponse<{ summary: string; items: FeedItem[] }>> {
	return api.get<{ summary: string; items: FeedItem[] }>(`${BASE}/feed/digest?hours=${hours}`);
}

// ============================================================================
// Automations
// ============================================================================

export async function getAutoHubAutomations(): Promise<ApiResponse<AutoHubAutomation[]>> {
	return api.get<AutoHubAutomation[]>(`${BASE}/automations`);
}

export async function getAutoHubAutomation(id: number): Promise<ApiResponse<AutoHubAutomation>> {
	return api.get<AutoHubAutomation>(`${BASE}/automations/${id}`);
}

export async function createAutoHubAutomation(data: Partial<AutoHubAutomation>): Promise<ApiResponse<AutoHubAutomation>> {
	return api.post<AutoHubAutomation>(`${BASE}/automations`, data);
}

export async function updateAutoHubAutomation(id: number, data: Partial<AutoHubAutomation>): Promise<ApiResponse<AutoHubAutomation>> {
	return api.patch<AutoHubAutomation>(`${BASE}/automations/${id}`, data);
}

export async function deleteAutoHubAutomation(id: number): Promise<void> {
	return api.delete(`${BASE}/automations/${id}`);
}

export async function runAutoHubAutomation(id: number): Promise<ApiResponse<{ success: boolean; result: any }>> {
	return api.post<{ success: boolean; result: any }>(`${BASE}/automations/${id}/run`);
}

export async function enableAutoHubAutomation(id: number): Promise<ApiResponse<AutoHubAutomation>> {
	return api.post<AutoHubAutomation>(`${BASE}/automations/${id}/enable`);
}

export async function disableAutoHubAutomation(id: number): Promise<ApiResponse<AutoHubAutomation>> {
	return api.post<AutoHubAutomation>(`${BASE}/automations/${id}/disable`);
}

export async function getAutomationResults(id: number, limit = 50): Promise<ApiResponse<any[]>> {
	return api.get<any[]>(`${BASE}/automations/${id}/results?limit=${limit}`);
}

export async function duplicateAutomation(id: number): Promise<ApiResponse<AutoHubAutomation>> {
	return api.post<AutoHubAutomation>(`${BASE}/automations/${id}/duplicate`);
}

export async function exportAutomation(id: number): Promise<ApiResponse<any>> {
	return api.get<any>(`${BASE}/automations/${id}/export`);
}

export async function importAutomation(data: any): Promise<ApiResponse<AutoHubAutomation>> {
	return api.post<AutoHubAutomation>(`${BASE}/automations/import`, data);
}

// ============================================================================
// AI Skills
// ============================================================================

export async function getSkills(): Promise<ApiResponse<AISkill[]>> {
	return api.get<AISkill[]>(`${BASE}/skills`);
}

export async function getSkill(id: number): Promise<ApiResponse<AISkill>> {
	return api.get<AISkill>(`${BASE}/skills/${id}`);
}

export async function createSkill(data: Partial<AISkill>): Promise<ApiResponse<AISkill>> {
	return api.post<AISkill>(`${BASE}/skills`, data);
}

export async function updateSkill(id: number, data: Partial<AISkill>): Promise<ApiResponse<AISkill>> {
	return api.patch<AISkill>(`${BASE}/skills/${id}`, data);
}

export async function deleteSkill(id: number): Promise<void> {
	return api.delete(`${BASE}/skills/${id}`);
}

export async function testSkill(id: number, input: string): Promise<ApiResponse<{ output: string }>> {
	return api.post<{ output: string }>(`${BASE}/skills/${id}/test`, { input });
}

export async function fabricateSkill(
	description: string,
	file?: File | null
): Promise<ApiResponse<Record<string, any>>> {
	const formData = new FormData();
	formData.append('description', description);
	if (file) formData.append('file', file);
	const response = await fetch(`${BASE}/skills/fabricate`, {
		method: 'POST',
		credentials: 'include',
		body: formData,
	});
	if (!response.ok) {
		const error = await response.json().catch(() => ({
			detail: response.statusText,
		}));
		throw error;
	}
	return response.json();
}

// ============================================================================
// Alert Rules & History
// ============================================================================

export async function getAlertRules(): Promise<ApiResponse<AlertRule[]>> {
	return api.get<AlertRule[]>(`${BASE}/alerts/rules`);
}

export async function createAlertRule(data: Partial<AlertRule>): Promise<ApiResponse<AlertRule>> {
	return api.post<AlertRule>(`${BASE}/alerts/rules`, data);
}

export async function updateAlertRule(id: number, data: Partial<AlertRule>): Promise<ApiResponse<AlertRule>> {
	return api.patch<AlertRule>(`${BASE}/alerts/rules/${id}`, data);
}

export async function deleteAlertRule(id: number): Promise<void> {
	return api.delete(`${BASE}/alerts/rules/${id}`);
}

export async function getAlertHistory(params?: {
	rule_id?: number;
	severity?: string;
	acknowledged?: boolean;
	limit?: number;
}): Promise<ApiResponse<AlertHistory[]>> {
	const query = new URLSearchParams();
	if (params?.rule_id) query.set('rule_id', String(params.rule_id));
	if (params?.severity) query.set('severity', params.severity);
	if (params?.acknowledged !== undefined) query.set('acknowledged', String(params.acknowledged));
	if (params?.limit) query.set('limit', String(params.limit));
	const qs = query.toString();
	return api.get<AlertHistory[]>(`${BASE}/alerts/history${qs ? '?' + qs : ''}`);
}

export async function acknowledgeAlertItem(id: number): Promise<ApiResponse<AlertHistory>> {
	return api.post<AlertHistory>(`${BASE}/alerts/history/${id}/acknowledge`);
}

// ============================================================================
// Automation Variables
// ============================================================================

export interface AutomationVariable {
	id: number;
	automation_id: number;
	key: string;
	value: string;
	is_secret: boolean;
	description: string | null;
	created_at: string;
	updated_at: string | null;
}

export async function getAutomationVariables(automationId: number): Promise<ApiResponse<AutomationVariable[]>> {
	return api.get<AutomationVariable[]>(`${BASE}/automations/${automationId}/variables`);
}

export async function createAutomationVariable(
	automationId: number,
	data: { key: string; value?: string; is_secret?: boolean; description?: string }
): Promise<ApiResponse<AutomationVariable>> {
	return api.post<AutomationVariable>(`${BASE}/automations/${automationId}/variables`, data);
}

export async function updateAutomationVariable(
	automationId: number,
	varId: number,
	data: { key?: string; value?: string; is_secret?: boolean; description?: string }
): Promise<ApiResponse<AutomationVariable>> {
	return api.patch<AutomationVariable>(`${BASE}/automations/${automationId}/variables/${varId}`, data);
}

export async function deleteAutomationVariable(automationId: number, varId: number): Promise<void> {
	return api.delete(`${BASE}/automations/${automationId}/variables/${varId}`);
}

export async function bulkImportVariables(
	automationId: number,
	text: string
): Promise<ApiResponse<AutomationVariable[]>> {
	return api.post<AutomationVariable[]>(`${BASE}/automations/${automationId}/variables/bulk`, { text });
}

export async function revealVariable(
	automationId: number,
	varId: number
): Promise<ApiResponse<AutomationVariable>> {
	return api.get<AutomationVariable>(`${BASE}/automations/${automationId}/variables/${varId}/reveal`);
}

// ============================================================================
// Global Variables
// ============================================================================

export interface GlobalVariable {
	id: number;
	automation_id: null;
	key: string;
	value: string;
	is_secret: boolean;
	description: string | null;
	created_at: string;
	updated_at: string | null;
}

export async function getGlobalVariables(): Promise<ApiResponse<GlobalVariable[]>> {
	return api.get<GlobalVariable[]>(`${BASE}/variables`);
}

export async function createGlobalVariable(
	data: { key: string; value?: string; is_secret?: boolean; description?: string }
): Promise<ApiResponse<GlobalVariable>> {
	return api.post<GlobalVariable>(`${BASE}/variables`, data);
}

export async function updateGlobalVariable(
	varId: number,
	data: { key?: string; value?: string; is_secret?: boolean; description?: string }
): Promise<ApiResponse<GlobalVariable>> {
	return api.patch<GlobalVariable>(`${BASE}/variables/${varId}`, data);
}

export async function deleteGlobalVariable(varId: number): Promise<void> {
	return api.delete(`${BASE}/variables/${varId}`);
}

export async function revealGlobalVariable(
	varId: number
): Promise<ApiResponse<GlobalVariable>> {
	return api.get<GlobalVariable>(`${BASE}/variables/${varId}/reveal`);
}

export async function bulkImportGlobalVariables(
	text: string
): Promise<ApiResponse<GlobalVariable[]>> {
	return api.post<GlobalVariable[]>(`${BASE}/variables/bulk`, { text });
}

// ============================================================================
// Webhook Token
// ============================================================================

export async function generateWebhookToken(
	automationId: number
): Promise<ApiResponse<{ webhook_token: string }>> {
	return api.post<{ webhook_token: string }>(
		`${BASE}/automations/${automationId}/webhook-token`
	);
}

export async function deleteWebhookToken(
	automationId: number
): Promise<void> {
	return api.delete(
		`${BASE}/automations/${automationId}/webhook-token`
	);
}
