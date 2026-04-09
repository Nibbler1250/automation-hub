/**
 * Types for the Automation Hub module
 */

export interface Project {
	id: number;
	name: string;
	description: string | null;
	icon: string | null;
	color: string | null;
	is_active: boolean;
	created_at: string;
}

export interface Machine {
	id: number;
	name: string;
	hostname: string;
	ssh_user: string;
	ssh_port: number;
	status: string;
	last_seen_at: string | null;
	os_info: string | null;
	is_active: boolean;
}

export interface Job {
	id: number;
	project_id: number | null;
	machine_id: number;
	name: string;
	job_type: string;
	schedule: string | null;
	command: string | null;
	description: string | null;
	status: string;
	is_managed: boolean;
	healthcheck_uuid: string | null;
	last_run_at: string | null;
	next_run_at: string | null;
	last_exit_code: number | null;
}

export interface Source {
	id: number;
	project_id: number | null;
	name: string;
	source_type: string;
	config: Record<string, any>;
	ai_config: Record<string, any> | null;
	is_active: boolean;
	poll_schedule: string | null;
	last_polled_at: string | null;
}

export interface FeedItem {
	id: number;
	source_id: number;
	project_id: number | null;
	title: string | null;
	content: string | null;
	url: string | null;
	author: string | null;
	published_at: string | null;
	item_type: string;
	ai_summary: string | null;
	is_read: boolean;
	is_starred: boolean;
	is_saved: boolean;
	tags: string[] | null;
	created_at: string;
}

export interface AutoHubAutomation {
	id: number;
	project_id: number | null;
	name: string;
	automation_type: string;
	is_active: boolean;
	schedule: string | null;
	config: Record<string, any>;
	ai_config: Record<string, any> | null;
	action_config: Record<string, any>;
	last_run_at: string | null;
	webhook_token: string | null;
}

export interface AISkill {
	id: number;
	name: string;
	description: string | null;
	model: string;
	skill_type: string;
	system_prompt: string | null;
	user_prompt_template: string;
	output_format: string;
	max_tokens: number;
	temperature: string;
	example_input: string | null;
	example_output: string | null;
	preprocessing: string | null;
	postprocessing: string | null;
	few_shot_examples: string | null;
	output_schema: string | null;
	tags: string | null;
	created_at: string;
	updated_at: string | null;
}

export interface AlertRule {
	id: number;
	name: string;
	job_id: number | null;
	machine_id: number | null;
	condition: string;
	threshold_value: string | null;
	notify_ntfy: boolean;
	notify_telegram: boolean;
	notify_github: boolean;
	notify_mqtt: boolean;
	cooldown_minutes: number;
	is_active: boolean;
}

export interface AlertHistory {
	id: number;
	rule_id: number | null;
	severity: string;
	message: string;
	acknowledged: boolean;
	created_at: string;
}

export interface DashboardSummary {
	machines_online: number;
	machines_total: number;
	jobs_active: number;
	jobs_failed: number;
	jobs_total: number;
	sources_active: number;
	automations_active: number;
	alerts_unacked: number;
	feed_unread: number;
}

export interface ServiceStatus {
	name: string;
	url: string;
	status: string;
}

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
