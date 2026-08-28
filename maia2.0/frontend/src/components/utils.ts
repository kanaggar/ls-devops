import { IStatus } from "./types";
import { ScopeType } from "../hooks/ChatContextProvider";
import { IUserDetails } from "../hooks/provider";
import { OktaAuth} from '@okta/okta-auth-js';

export const isLocalhost = window.location.href.startsWith("http://localhost");
export const bearer = "Bearer "
export const getServerUrl = () => {
  const apiKey = import.meta.env.VITE_WORKFLOWS_URL;
  return apiKey;
};
export const getOktaSettings = () => {
    const oktaSettings = JSON.parse(import.meta.env.VITE_OKTA_SETTINGS);
    return oktaSettings;
};

export const getMaiaServerUrl = () => {
  const apiKey = import.meta.env.VITE_CHAT_URL;
  return `${apiKey}/maia`;
};

let userSessionExpiry: number;
export const setUserSessionExpiry = (sessionExpiry: number = 0) => {
  userSessionExpiry = sessionExpiry;
};

let accessToken : string | undefined;
export const setAccessToken = (token: string | undefined) => {
  accessToken = token;
};


let idToken : string | undefined;
export const setIdToken = (token: any) => {
  idToken = token;
};

export const getAccessTokenDetails = () => {
  const accessTokenDetails= {
    "accessToken" : accessToken,
    "userSessionExpiry" : userSessionExpiry,
    "accessTokenExpiry" : accessTokenExpiry,
  }
  return accessTokenDetails
};

let accessTokenExpiry: number;
export const setAccessTokenExpiry = (tokenExpiry: number = 0) => {
  accessTokenExpiry = tokenExpiry;
};

export function truncateText(text: string, length = 50) {
  if (text.length > length) {
    return text.substring(0, length) + " ...";
  }
  return text;
}

export function toTitleCase(str: string) {
  return str.replace(/\w\S*/g, (txt) => {
    return txt.charAt(0).toUpperCase() + txt.substr(1).toLowerCase();
  });
};

export function fetchJSON(
  url: string | URL,
  payload: any = {},
  onSuccess: (data: any) => void,
  onError: (error: IStatus) => void,
  setDepartmentParams: boolean = false,
  workflowsDepartment?: string,
  user?: IUserDetails | null,
) {
  
  checkAndRenewTokens(oktaAuth , userSessionExpiry , accessTokenExpiry , onError)
  payload = {
    ...payload,
    headers: {
      ...payload.headers,
      ...(isLocalhost ? {} : { Authorization: bearer + accessToken })
    }
  };

  if (setDepartmentParams && workflowsDepartment && user) {
    url = new URL(`${url}`);
    let params = new URLSearchParams(url.search);
    if (
      workflowsDepartment &&
      !workflowsDepartment.toLowerCase().includes("default")
    ) {
      params.set("group", user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.grp);
      url.search = params.toString();
    }
  }
  
  return fetch(url, payload)
    .then(function (response) {
      if (response.status === 200 || response.status === 201) {
        return response.json().then(function (data) {
          onSuccess(data);
        });
      } else {
        console.log(
          `Looks like there was a problem. Status Code: ${response.status}`,
          response
        );
        response.json().then(function (data) {
          console.log("Error data", data);
          onError({
            status: false,
            message: `${data.error}`
          });
        });

        return;
      }
    })
    .catch(function (err) {
      onError({
        status: false,
        message: `There was an error connecting to server. (${err}) `,
      });
    });
}

export const checkAndRenewTokens = (oktaAuth : OktaAuth , userSessionExpiry : number , accessTokenExpiry : number , onError: (error: IStatus) => void) =>{
  const currentTime = Math.floor(Date.now() / 1000);
  if (!isLocalhost && userSessionExpiry && currentTime >= userSessionExpiry) {
    oktaAuth.signInWithRedirect()
  }
  if (!isLocalhost && accessTokenExpiry && currentTime >= accessTokenExpiry) {
    Promise.all([
      oktaAuth.tokenManager.renew('accessToken'),
      oktaAuth.tokenManager.renew('idToken')
    ]).then(([renewedAccessToken, renewedIdToken]) => {
      if (renewedAccessToken && 'accessToken' in renewedAccessToken) {
        oktaAuth.tokenManager.add(
          "accessToken",
          renewedAccessToken
        );
        const accessToken = renewedAccessToken.accessToken;
        setAccessToken(accessToken);
        setAccessTokenExpiry(renewedAccessToken.expiresAt)
      } else {
        console.error('Failed to renew access token');
      }
      if (renewedIdToken && 'idToken' in renewedIdToken) {
        oktaAuth.tokenManager.add(
          "idToken",
          renewedIdToken
        );
        const idToken = renewedIdToken.idToken;
        console.log('Renewed ID Token:', idToken);
        setIdToken(idToken); 
      } else {
        console.error('Failed to renew ID token');
      }
    }).catch(onError);
  }
}

export const timeAgo = (dateString: string): string => {
  // Parse the date string into a Date object
  const timestamp = new Date(dateString);

  // Check for invalid date
  if (isNaN(timestamp.getTime())) {
    throw new Error("Invalid date string provided.");
  }

  // Get the current time
  const now = new Date();

  // Calculate the difference in milliseconds
  const timeDifference = now.getTime() - timestamp.getTime();

  // Convert time difference to minutes and hours
  const minutesAgo = Math.floor(timeDifference / (1000 * 60));
  const hoursAgo = Math.floor(minutesAgo / 60);

  // Format the date into a readable format e.g. "November 27"
  const options: Intl.DateTimeFormatOptions = { month: "long", day: "numeric" };
  const formattedDate = timestamp.toLocaleDateString(undefined, options);

  // Determine the time difference string
  let timeAgoStr: string;
  if (minutesAgo < 1) {
    timeAgoStr = "just now";
  } else if (minutesAgo < 60) {
    // Less than an hour ago, display minutes
    timeAgoStr = `${minutesAgo} ${minutesAgo === 1 ? "minute" : "minutes"} ago`;
  } else if (hoursAgo < 24) {
    // Less than a day ago, display hours
    timeAgoStr = `${hoursAgo} ${hoursAgo === 1 ? "hour" : "hours"} ago`;
  } else {
    // More than a day ago, display the formatted date
    timeAgoStr = formattedDate;
  }

  // Return the final readable string
  return timeAgoStr;
};
export const generateFileName = (module: string = "MAIA Conversation") => {
  const now = new Date();

  // Get components of the date and time
  const year = now.getFullYear();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  const hours = String(now.getHours()).padStart(2, "0");
  const minutes = String(now.getMinutes()).padStart(2, "0");
  const seconds = String(now.getSeconds()).padStart(2, "0");

  // Format the timestamp
  const timestamp = `${year}-${month}-${day} ${hours}-${minutes}-${seconds}`;

  return `${timestamp} ${module}.txt`;
};

export function handleAuthError(error: any) {
  if (error.errorCode === 'AuthSdkError') {
    if (error.errorSummary.includes('PKCE')) {
      console.error('PKCE codeVerifier error detected. Reloading page.');
      const originalUrl = window.location.href.split("?")[0];
      window.history.replaceState({}, document.title, originalUrl);
      window.location.reload();
    }
  } else {
    console.error('Unhandled authentication error:', error);
  }
}

export const getScopeValue = (currentScope: string) => {
  switch (currentScope) {
    case ScopeType.LLMChat:
      return "";
    case ScopeType.KnowledgeChat:
      return "knowledge-base";
    case ScopeType.InternetChat:
      return "internet-search";
    case ScopeType.InSessionChat:
      return "in-session";
    case ScopeType.InSessionImageChat:
      return "in-session-image";
    case ScopeType.DatabaseChat:
      return "database";
    case ScopeType.ImageGeneration:
      return "image-generation";
    default:
      return "";
  }
};



let oktaSettings = getOktaSettings()
export const oktaAuth = new OktaAuth({
  issuer: oktaSettings.issuer,
  clientId: oktaSettings.clientId,
  redirectUri: oktaSettings.redirectUri,
  scopes: oktaSettings.scopes,
  responseType : oktaSettings.responseType,
  pkce : true,
  tokenManager : {
    autoRenew : true,
    autoRemove : true
  }
});

export const objectURLToBlob = async (objectURL: string): Promise<Blob> => {
  const response = await fetch(objectURL);
  const blob = await response.blob();
  return blob;
};

export const convertBase64 = (file: File) => {
  return new Promise((resolve, reject) => {
    const fileReader = new FileReader();
    fileReader.readAsDataURL(file);
    fileReader.onload = () => {
      resolve(fileReader.result);
    };
    fileReader.onerror = (error) => {
      reject(error);
    };
  });
};

export const base64ToBlob = (base64String: string) => {
  const parts = base64String.split(";base64,");
  const contentType = parts[0].split(":")[1];
  const raw = window.atob(parts[1]);
  const rawLength = raw.length;
  const uint8Array = new Uint8Array(rawLength);

  for (let i = 0; i < rawLength; ++i) {
    uint8Array[i] = raw.charCodeAt(i);
  }

  return new Blob([uint8Array], { type: contentType });
};

export const downloadBase64File = (fileName: string, base64String: string | undefined) => {
  if (!base64String) return;
  const blob = base64ToBlob(base64String);
  const url = window.URL.createObjectURL(blob);

  const a = document.createElement("a");
  a.style.display = "none";
  a.href = url;
  a.download = fileName;
  document.body.appendChild(a);
  a.click();

  window.URL.revokeObjectURL(url);
};

//dictionary for mime-types
//accpets filetype and returns corresponding mime-types
export const fileTypeDictionary: { [key: string]: string } = {
  xlsx: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  pdf: "application/pdf",
  docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  pptx: "application/vnd.openxmlformats-officedocument.presentationml.presentation",
  txt: "text/plain"
};

export const getMimeType = (word: string): string | null => {
  return fileTypeDictionary[word] || null;
};

export const tooltipContent: {[key: string]: string} = {
  newAgentName: "An agent is an autonomous unit designed to perform tasks, make decisions, and communicate with others agents",
  agentRole: "Defines the agent's function within a team. It determines the kind of tasks the agent is best suited for",
  agentGoal: "The individual objective that the agent aims to achieve. It guides the agent's decision-making process",
  backStory: "Provides context to the agent's role and goal, enriching the interaction and collaboration dynamics",
  selectLLM: "Represents the language model that will run the agent",
  maxIteration: "Maximum number of iterations the agent can perform before being forced to give its best answer",
  allowDelegation: "Agents can delegate tasks or questions to one another, ensuring that each task is handled by the most suitable agent",
  newTaskName: "Set a name for your task",
  taskDescription: "A clear, concise statement of what the task entails",
  selectAgentForTask: "Select the agent responsible for the task, from the previous step",
  expectedOutput: "A detailed description of what the task's completion looks like",
  selectTools: "The functions or capabilities the agent can utilize to perform the task",
  dependencies: "Tasks that are dependent on this must be completed prior to the execution of this task",
  executeAsynchronously: "If set, the task executes asynchronously, allowing progression without waiting for completion of other tasks",
  newWorkflowName: "Set a name for this workflow",
  selectTaskForWorkFlow: "What tasks would you like this workflow to perform?",
  workflowOutput: "Specify whether the workflow should return the full output, including all task results or only the final output",
  newSessionName: "Set a name for this session",
  selectWorkflowForSession: "Select a workflow from the previous step",
  selectDepartment: "Select a department",
  selectKnowledgeBase: "Select a knowledge base",
  copy: "Copy",
  copied: "Copied",
  readAloud: "Read Aloud",
  stop: "Stop",
  regenerate: "Regenerate",
  export: "Export",
  kbfilesListDisabled: "Select a knowledge base to view and download files list. (Document type only)",
  kbfilesListEnabled: "Click to view and download files list"
}