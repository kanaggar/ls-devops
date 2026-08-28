import React, {
  useState,
  createContext,
  useContext,
  useEffect,
  useCallback,
} from "react";
import {
  IAgentConfig,
  ISessionConfig,
  ITaskConfig,
  IToolsConfig,
  IUser,
  IWorkflowConfig,
  LLM,
  IAppConfig,
  ISpeak,
} from "../components/types";
import {
  fetchJSON,
  getMaiaServerUrl,
  getServerUrl,
  setAccessToken,
  setUserSessionExpiry,
  setAccessTokenExpiry,
  getAccessTokenDetails,
  setIdToken,
  getOktaSettings,
  isLocalhost,
  checkAndRenewTokens,
  bearer
} from "../components/utils";
import message from "antd/es/message";
import { json, useNavigate } from "react-router-dom";
import { useOktaAuth } from '@okta/okta-react';
import { TokenResponse, AccessToken, IDToken, Token } from '@okta/okta-auth-js';

export interface IUserDetails {
  user_info: IUser;
  departments: IDepartment[];
  workflows_enabled: boolean;
  client_app_config: IAppConfig;
  isAdvancedUser: boolean;
  image_generation_enabled: boolean;
  chat_user_groups: string[];
  kb_internet_search_enabled: boolean;
  streaming_enabled: false;
  translation_enabled: boolean;
  internet_search_enabled: boolean;
}

interface IDepartment {
  dpt: string;
  grp: string;
  grp_kb: string;
  grp_access: string[];
  isAdmin: Boolean;
}

interface AppContextType {
  appLoading: boolean;
  setAppLoading: (value: boolean) => void;
  user: IUserDetails | null;
  llm: LLM[];
  setUser: React.Dispatch<React.SetStateAction<IUserDetails | null>>;
  agents: IAgentConfig[] | null;
  setAgents: (data: IAgentConfig[]) => void;
  updateAgentData: (data: IAgentConfig) => void;
  tasks: ITaskConfig[] | null;
  setTasks: (data: ITaskConfig[]) => void;
  updateTaskData: (data: ITaskConfig) => void;
  workFlows: IWorkflowConfig[] | null;
  setWorkFlows: (data: IWorkflowConfig[]) => void;
  updateWorkFlowData: (data: IWorkflowConfig) => void;
  sessions: ISessionConfig[] | null;
  setSessions: (data: ISessionConfig[]) => void;
  updateSessionData: (data: ISessionConfig) => void;
  currentSession: ISessionConfig | null;
  setCurrentSession: (data: ISessionConfig | null) => void;
  updateCurrentSessionData: (data: ISessionConfig) => void;
  tools: IToolsConfig[] | null;
  modelConfigs: any | [];
  setModelConfigs: any | [];
  workflowsDepartment: string;
  setWorkflowsDepartment: (department: string) => void;
  chatDepartment: string;
  setChatDepartment: (department: string) => void;
  speakArray: ISpeak[];
  setSpeakArray: React.Dispatch<React.SetStateAction<ISpeak[]>>;
  allWorkflowsDepartment: string[] | null
  allChatDepartment: string[] | null
  translationLanguages: any | [];
}

const AppContext = createContext<AppContextType | undefined>(undefined);

export const useApp = (): AppContextType => {
  const context = useContext(AppContext);
  if (!context) {
    throw new Error("useApp must be used within an AppProvider");
  }
  return context;
};

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({
  children,
}) => {
  const [appLoading, setAppLoading] = useState(true);
  const [user, setUser] = useState<IUserDetails | null>(null);
  const [agents, setAgents] = useState<IAgentConfig[]>([]);
  const [tasks, setTasks] = useState<ITaskConfig[]>([]);
  const [workFlows, setWorkFlows] = useState<IWorkflowConfig[]>([]);
  const [sessions, setSessions] = useState<ISessionConfig[] | null>(null);
  const [currentSession, setCurrentSession] = useState<ISessionConfig | null>(
    null
  );
  const [tools, setTools] = useState<IToolsConfig[] | null>(null);
  const [modelConfigs, setModelConfigs] = useState<any | []>([]);
  const [workflowsDepartment, setWorkflowsDepartment] = useState<string>("");
  const [chatDepartment, setChatDepartment] = useState<string>("");
  const [speakArray, setSpeakArray] = useState<ISpeak[]>([])
  const [allWorkflowsDepartment, setAllWorkflowsDepartment] = useState<string[]>([]);
  const [allChatDepartment, setAllChatDepartment] = useState<string[]>([]);
  const [translationLanguages, setTranslationLanguages] = useState<any | []>([]);
  const navigate = useNavigate();
  const { oktaAuth, authState } = useOktaAuth();

  const serverUrl = getServerUrl();
  const maiaServerUrl = getMaiaServerUrl();
  const apiEndpoints = {
    agents: `${serverUrl}/agents`,
    tasks: `${serverUrl}/tasks`,
    workFlows: `${serverUrl}/workflows`,
    tools: `${serverUrl}/tools`,
    sessions: `${serverUrl}/sessions`,
    authUrl: `${maiaServerUrl}/get-auth-url`,
    userDetails: `${maiaServerUrl}/user`,
    model_configs: `${maiaServerUrl}/model-configs`,
    translation: `${maiaServerUrl}/translation`,
  };


  const fetchModelConfigs = () => {
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      setModelConfigs(data.data);
    };

    const onError = (err: any) => {
      console.error("Error during model configs fetching:", err);
    };

    fetchJSON(apiEndpoints.model_configs, payLoad, onSuccess, onError);
  };

  const fetchDocumentTranslationLanguages = async (translation_enabled: boolean) => {
    if (!translation_enabled) {
      return;
    }

    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      const translationLanguages = JSON.parse(data);
      setTranslationLanguages(translationLanguages);
    };

    const onError = (err: any) => {
      console.error("Error during document translation languages fetching:", err);
    };

    fetchJSON(apiEndpoints.translation, payLoad, onSuccess, onError);
  };

  const fetchUserDetails = (idToken: any) => {
    const payLoad = {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        idToken: idToken,
      }),
    };

    const onSuccess = (data: IUserDetails) => {
      if (data.departments.length > 0) {
        setUser(data);
        fetchModelConfigs();
        fetchDocumentTranslationLanguages(data.translation_enabled);
        const originalUrl = window.location.href.split("?")[0];
        window.history.replaceState({}, document.title, originalUrl);
        if (!data.workflows_enabled) {
          setAppLoading(false);
        }
      } else {
        navigate("redirect");
      }
    };
    const onError = (err: any) => {
      message.error(err.message);
      navigate("redirect");
      setAppLoading(false);
    };
    fetchJSON(apiEndpoints.userDetails, payLoad, onSuccess, onError);
  };


  oktaAuth.tokenManager.on('renewed', (key, newToken) => {
    if (newToken && 'accessToken' in newToken) {
      setAccessTokenExpiry(newToken?.expiresAt);
      oktaAuth.tokenManager.add(
        "accessToken",
        newToken
      );
      setAccessToken(newToken["accessToken"])
      if (newToken?.claims?.auth_time) {
        const oktaSettings = getOktaSettings()
        const userSessionExpiry = newToken.claims.auth_time + Number(oktaSettings.sessionExpiresIn)
        setUserSessionExpiry(userSessionExpiry)
      }
    }
    if (newToken && 'idToken' in newToken) {
      oktaAuth.tokenManager.add(
        "idToken",
        newToken
      );
      setIdToken(newToken?.idToken)
    }
  });

  oktaAuth.tokenManager.on('error', (err) => {
    console.error('Token renewal error:', err);
    oktaAuth.signInWithRedirect()
  });

  const updateData = useCallback(
    (setData: any) => (data: any) => {
      setData((prevData: any) => {
        if (Array.isArray(data)) {
          const newData = data.reduce(
            (acc, item) => {
              const existingIndex = acc.findIndex(
                (existingItem: any) => existingItem.sk === item.sk
              );
              if (existingIndex !== -1) {
                acc[existingIndex] = item;
              } else {
                acc = [item, ...acc];
              }
              return acc;
            },
            [...prevData]
          );

          return newData;
        } else {
          const existingIndex = prevData.findIndex(
            (item: any) => item.sk === data.sk
          );
          if (existingIndex !== -1) {
            return prevData.map((item: any, index: any) =>
              index === existingIndex ? data : item
            );
          } else {
            return [data, ...prevData];
          }
        }
      });
    },
    []
  );

  useEffect(() => {
    if (user !== null) {
      const chatDepartments =
        user?.departments
          ?.filter(
            (item) =>
              Array.isArray(item.grp_access) && item.grp_access.includes("chat")
          )
          ?.map((item) => item.dpt) || [];
      setAllChatDepartment(chatDepartments);
      setChatDepartment(chatDepartments[0] || "");

      if (user?.workflows_enabled) {
        const workflowDepartments =
          user?.departments
            ?.filter(
              (item) =>
                Array.isArray(item.grp_access) &&
                item.grp_access.includes("workflows")
            )
            ?.map((item) => item.dpt) || [];
        setAllWorkflowsDepartment(workflowDepartments);
        setWorkflowsDepartment(workflowDepartments[0] || "");
      } else {
        setAppLoading(false);
      }
    }
  }, [user]);


  useEffect(() => {
    if (workflowsDepartment !== "") {
      setAppLoading(true);
      fetchApiData();
    }
  },[workflowsDepartment])


  const fetchApiData = async () => {
    try {
      const groupParam = user?.departments.find(item => item.dpt === workflowsDepartment)?.grp;
      const endpoints = [
        apiEndpoints.agents,
        apiEndpoints.tasks,
        apiEndpoints.workFlows,
        apiEndpoints.tools,
        apiEndpoints.sessions,
      ];

      const responses = await Promise.all(
        endpoints.map((endpoint) => {
          const url = new URL(endpoint);
          // Filter the tools since we do not need to append the group params
          if (groupParam && url.href !== apiEndpoints.tools) {
            url.searchParams.append("group", groupParam);
          }
          const accessToken: any = getAccessTokenDetails();
          const onError = (err: any) => {
            message.error(err.message);
          };
          checkAndRenewTokens(oktaAuth, accessToken?.userSessionExpiry, accessToken.setAccessTokenExpiry, onError)
          return fetch(url, {
            headers: {
              ...(isLocalhost ? {} : { Authorization: bearer + accessToken?.accessToken })
            }
          });
        })
      );

      const dataPromises = responses.map(async (response) => {
        if (!response.ok) {
          throw new Error("Network response was not ok");
        }
        return await response.json();
      });

      let [agents, tasks, workFlows, tools, sessions] = await Promise.all(
        dataPromises
      );

      agents = {
        data: agents.data.filter((item: IAgentConfig) => !item.isDeleted),
      };
      tasks = {
        data: tasks.data.filter((item: ITaskConfig) => !item.isDeleted),
      };
      workFlows = {
        data: workFlows.data.filter((item: IWorkflowConfig) => !item.isDeleted),
      };
      tools = {
        data: tools.data.filter((item: IToolsConfig) => !item.isDeleted),
      };
      sessions = {
        data: sessions.data.filter((item: ISessionConfig) => !item.isDeleted),
      };

      setAgents(agents.data);
      setTasks(tasks.data);
      setWorkFlows(workFlows.data);
      setTools(tools.data);
      setSessions(sessions.data);
    } catch (error) {
      message.error(
        "Something went wrong. Please try again by refreshing the page."
      );
    } finally {
      setAppLoading(false);
    }
  };

  useEffect(() => {
    if (
      import.meta.env.MODE === "development" ||
      import.meta.env.MODE === "localDev"
    ) {
      const userDetails = JSON.parse(import.meta.env.VITE_USER_DETAILS);
      if (userDetails) {
        setUser(userDetails);
        fetchModelConfigs();
        fetchDocumentTranslationLanguages(userDetails.translation_enabled);
      }
      if (!userDetails.workflows_enabled) {
        setAppLoading(false);
      }
      return;
    }
    handleAuthorization();
  }, []);


  const handleAuthorization = async () => {
    const queryParams = new URLSearchParams(window.location.search);
    const code = queryParams.get("code");
    const state = queryParams.get("state");
    const error = queryParams.get("error");
    const errorDescription = queryParams.get("error_description");

    if (state && error && errorDescription) {
      navigate("redirect");
    }
    else if (code && state) {
      try {
        const tokenResponse: TokenResponse = await oktaAuth.token.parseFromUrl();
        if ((tokenResponse.tokens.idToken) && (tokenResponse.tokens.accessToken)) {
          let userSessionExpiry
          oktaAuth.tokenManager.add(
            "idToken",
            tokenResponse.tokens.idToken
          );
          oktaAuth.tokenManager.add(
            "accessToken",
            tokenResponse.tokens.accessToken
          );
          setAccessToken(tokenResponse.tokens.accessToken.accessToken)
          setIdToken(tokenResponse.tokens.idToken.idToken)
          setAccessTokenExpiry(tokenResponse.tokens.accessToken.expiresAt)
          if (tokenResponse.tokens.accessToken.claims.auth_time) {
            const oktaSettings = getOktaSettings()
            userSessionExpiry = tokenResponse.tokens.accessToken.claims.auth_time + Number(oktaSettings.sessionExpiresIn)
            setUserSessionExpiry(userSessionExpiry)
          }
          fetchUserDetails(tokenResponse.tokens.idToken.idToken)
        }
        else {
          oktaAuth.signInWithRedirect()
        }
      } catch (error) {
        console.error('Error handling tokens:', error);
        localStorage.setItem('okta-cache-storage', '{}')
        localStorage.setItem('okta-shared-transaction-storage', '{}')
        localStorage.setItem('okta-token-storage', '{}')
        oktaAuth.signInWithRedirect()
      }
    } else {
      oktaAuth.signInWithRedirect();
    }
  };

  return (
    <AppContext.Provider
      value={{
        appLoading,
        setAppLoading,
        user,
        setUser,
        agents,
        setAgents,
        updateAgentData: updateData(setAgents),
        llm: Object.values(LLM),
        tasks,
        setTasks,
        updateTaskData: updateData(setTasks),
        workFlows,
        setWorkFlows,
        updateWorkFlowData: updateData(setWorkFlows),
        sessions,
        setSessions,
        updateSessionData: updateData(setSessions),
        tools,
        currentSession,
        setCurrentSession,
        updateCurrentSessionData: setCurrentSession,
        modelConfigs,
        setModelConfigs,
        workflowsDepartment,
        setWorkflowsDepartment,
        chatDepartment,
        setChatDepartment,
        speakArray,
        setSpeakArray,
        allWorkflowsDepartment,
        allChatDepartment,
        translationLanguages
      }}
    >
      {children}
    </AppContext.Provider>
  );
};
