export type StepStatus = 'pending' | 'running' | 'completed' | 'failed';
export type JobStatus = 'pending' | 'running' | 'completed' | 'failed';

export interface StepInfo {
  number: number;
  name: string;
  description: string;
  status: StepStatus;
}

export interface JobStatusResponse {
  job_id: string;
  status: JobStatus;
  current_step: number;
  total_steps: number;
  steps: StepInfo[];
  created_at: string;
  completed_at: string | null;
  error: string | null;
}

export interface PipelineConfig {
  date_range: string;
  start_date?: string;
  end_date?: string;
  send_email: boolean;
  custom_email?: string;
}

export interface ReportFile {
  filename: string;
  size_bytes: number;
  created_at: string;
  source: 'local' | 'gcs';
}
