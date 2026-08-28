export type NotificationType = "success" | "info" | "warning" | "error";

export enum LLM {
  Claude3Sonnet = "Claude 3 Sonnet",
}

export interface IBaseModel {
  sk?: string;
  name: string;
  userId: string;
  createdAt?: string;
  updatedAt?: string;
  createdBy?: string;
  userEmail?: string;
  isDeleted?: boolean;
}

export interface IUser {
  id: string;
  name: string;
  email: string;
}

export interface ISpeak {
  id: string;
  speechSynthesis: SpeechSynthesis,
  speakClass: SpeechSynthesisUtterance;
  isSpeaking: boolean
}

export interface IAppConfig {
  primary_title: string;
  secondary_title: string;
}

export interface IStatus {
  message: string;
  status: boolean;
  data?: any;
}

export interface IAgentConfig extends IBaseModel {
  role: string;
  goal: string;
  backstory: string;
  tools?: IToolsConfig[];
  maxIter: number;
  allowDelegation: boolean;
  llm?: string;
  pk?: string;
}

export interface ITaskCreation extends IBaseModel {
  description: string;
  agentId: string;
  agentName: string;
  expectedOutput: string;
  context?: string[];
  outputJson?: string;
  outputFile?: string;
  tools?: string[];
  asyncExecution?: boolean;
}

export interface ITaskConfig extends IBaseModel {
  description: string;
  agent?: IAgentConfig;
  agentId: string;
  agentName: string;
  expectedOutput: string;
  context?: ITaskConfig[];
  outputJson?: string;
  outputFile?: string;
  tools?: IToolsConfig[];
  asyncExecution?: boolean;
  pk?: string;
}

export interface IWorkflowCreation extends IBaseModel {
  tasks: string[];
  taskOrder: string[];
  fullOutput: boolean;
}

export interface IWorkflowConfig extends IBaseModel {
  tasks: ITaskConfig[];
  taskOrder: string[];
  fullOutput: boolean;
  pk?: string;
}

export interface ISessionConfig extends IBaseModel {
  workflow: IWorkflowConfig;
  workflowId: string;
  workflowName: string;
  sessionMetadata: IWorkflowConfig;
  pk?: string;
}

export interface IToolsConfig extends IBaseModel {
  description: string;
  parameters: any;
  type: string;
  location: string;
}

export interface ConfigProps<T> {
  open: boolean;
  onCancel: () => void;
  config: T | null;
  onConfirm: (values: T, isTouched: boolean) => void;
  disabled?: boolean;
  llms?: string[];
  isNewForm?: boolean;
}

export interface IModalTitle {
  title: string;
  isChatService?: boolean;
}
