import React, { useState, useRef, useEffect } from "react";
import {
  Button,
  Checkbox,
  CheckboxProps,
  Modal,
  Popover,
  Spin,
  Tooltip,
  Upload,
  UploadFile,
  UploadProps,
  message,
} from "antd";
import { Typography } from "antd";
import { LoadingOutlined, ExclamationCircleFilled, PauseCircleOutlined } from "@ant-design/icons";
const { Text } = Typography;
import {
  PaperAirplaneIcon,
  ArrowDownTrayIcon,
  PaperClipIcon,
  DocumentIcon,
  TrashIcon,
} from "@heroicons/react/24/outline";
import { v4 as uuidv4 } from "uuid";

import SettingsPanel from "./settingsPanel";
import ChatQuestion from "./question";
import ChatAnswer from "./answer";
import DocumentTranslationPanel from "./documentTranslationPanel";
import InternetSearchSettings from "./internetSearchSettings";

import {
  convertBase64,
  fetchJSON,
  generateFileName,
  getMaiaServerUrl,
  getScopeValue,
  objectURLToBlob,
  getAccessTokenDetails,
  checkAndRenewTokens,
  oktaAuth,
  bearer,
  tooltipContent
} from "../../utils";
import {
  ScopeType,
  useCurrentSettings,
} from "../../../hooks/ChatContextProvider";
import { useApp } from "../../../hooks/provider";
import { useConfirm } from "../../../hooks/ConfirmContext";
import { STATIC_MSG } from "../../../constant";

interface IMessage {
  text: string;
  source_documents: any[];
}

interface IChatMessage {
  id: string;
  user: string;
  response: {
    isLoading: boolean;
    data: IMessage[];
    streamData: IMessage[];
    isError: boolean;
    isStreaming: boolean;
    errorMsg? : string;
  };
}

interface IHistory {
  Human: string;
  AI: string;
}

interface DocumentTranslationPanelRef {
  handleFileChange: (event: React.ChangeEvent<HTMLInputElement>) => void;
}

const maxTotalSize = 200 * 1024 * 1024; // 200 MB in bytes

const ChatContainer = () => {
  const { confirm } = Modal;
  const [inputValue, setInputValue] = useState("");
  const [chatMessages, setChatMessages] = useState<IChatMessage[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [sessionID, setSessionID] = useState<string>("");
  const [fileList, setFileList] = useState<UploadFile[]>([]);
  const [imageFile, setImageFile] = useState<string>();
  const [imageBase64, setImageBase64] = useState<string>();
  const [userScrolled, setUserScrolled] = useState(false);
  const [newQuestionAsked, setNewQuestionAsked] = useState(false);
  const [controller, setController] = useState<any>(null);
  const pauseRef = useRef(false);

  const uploadRef = useRef<HTMLInputElement>(null);
  const uploadRefDocumentTranslation = useRef<HTMLInputElement>(null);
  const documentTranslationPanelRef = useRef<DocumentTranslationPanelRef>(null);
  const [isProgress, setIsProgress] = useState(false);
  const [internetSearchCheckBoxValue, setInternetSearchCheckBoxValue] =
    useState<boolean>(false);
  const [imageGenerationCheckBoxValue, setImageGenerationCheckBoxValue] =
    useState<boolean>(false);
  const [documentTranslationCheckBoxValue, setDocumentTranslationCheckBoxValue] =
    useState<boolean>(false);

  const [internetSearchCheckBoxDisabled, setInternetSearchCheckBoxDisabled] =
    useState<boolean>(false);
  const [imageGenerationCheckBoxDisabled, setImageGenerationCheckBoxDisabled] =
    useState<boolean>(false);
  const [documentTranslationCheckBoxDisabled, setDocumentTranslationCheckBoxDisabled] =
    useState<boolean>(false);
  const [inSessionUploadDisabled, setInSessionUploadDisabled] =
    useState<boolean>(false);
  const [fileContentType, setFileContentType] = useState<string>("");
  const [filePath, setFilePath] = useState<string>("");
  const [allKnowledgeBasesForThisUser, setAllKnowledgeBasesForThisUser] = useState<any>(null);

  const textareaRef: React.RefObject<HTMLTextAreaElement> = useRef(null);
  const chatContainerDivRef: React.RefObject<HTMLDivElement> = useRef(null);
  const messagesEndRef: React.RefObject<HTMLDivElement> = useRef(null);

  const serverUrl = getMaiaServerUrl();
  const knowledgeBaseUrl = `${serverUrl}/knowledge-base`;
  const conversationUrl = `${serverUrl}/conversation`;
  const createUploadRecordUrl = `${serverUrl}/sessions`;
  const presignedUrl = `${serverUrl}/presigned-url`;

  const {
    currentSettingsContext,
    hasInteractedWithChat,
    setInteractedWithChat,
    currentKnowledgeBase,
    setCurrentKnowledgeBase,
    selectedKnowledgeBase,
    currentScope,
    setCurrentScope,
    currentInternetSettings,
    scoreThreshold,
    hrCheckboxValue,
    setHrCheckboxValue,
    hrDefaultKB,
    setHrDefaultKB,
  } = useCurrentSettings();

  const { user, chatDepartment } = useApp();

  const { showConfirm, setResetModal, setCurrentInSessionFileType } =
    useConfirm();

  let timeoutId: ReturnType<typeof setTimeout> | null = null;

  const handleTextareaInput = () => {
    const textarea = textareaRef.current;
    if (textarea === null) return;
    setInputValue(textarea.value);
    textarea.style.height = "40px";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 250)}px`;
  };

  const [tokenCount, setTokenCount] = useState(0);

  useEffect(() => {
    setCurrentScope(ScopeType.LLMChat);
  }, []);

  /**
   * Scroll Behavior
   *
   * This section handles the scroll behavior for the component.
   * It does the following:
   * 
   * - Scroll to the bottom when:
   *   - a new question has been asked OR
   *   - the scrollbar is already at the bottom (so that it scrolls as the answer streams)
   * 
   * - Allow the user to scroll up if they want to
   *   - this helps them to stop and read the answer as it streams
   */
  useEffect(() => {
    const scrollContainer = chatContainerDivRef.current;
    if (scrollContainer) {
      const isScrolledToBottom = scrollContainer.scrollHeight - scrollContainer.clientHeight <= scrollContainer.scrollTop;

      if (!userScrolled || isScrolledToBottom || newQuestionAsked) {
        messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
        setNewQuestionAsked(false);
      }
    }
  }, [chatMessages, userScrolled]);

  const handleScroll = () => {
    const scrollContainer = chatContainerDivRef.current;

    if (scrollContainer) {
      const isScrolledToBottom = scrollContainer.scrollHeight - scrollContainer.clientHeight <= scrollContainer.scrollTop;
      setUserScrolled(!isScrolledToBottom);
    }
  };

  const getAllKnowledgeBases = () => {
    const url = `${knowledgeBaseUrl}?groups=${user?.departments.map((item) => item.grp).join(',')}`;
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        setAllKnowledgeBasesForThisUser(data);
      }
    };
    const onError = (err: any) => {
      message.error(err.message);
    };
    fetchJSON(url, payLoad, onSuccess, onError);
  };

  useEffect(() => {
    if (hasInteractedWithChat) {
      clearChat();
      clearTokenCount();
      setInteractedWithChat(false);
    }
  }, [hasInteractedWithChat]);

  useEffect(() => {
    if (currentScope) {
      if (
        currentScope === ScopeType.KnowledgeChat ||
        currentScope === ScopeType.DatabaseChat
      ) {
        clearChat();
        clearTokenCount();
        setInternetSearchCheckBoxDisabled(true);
        setImageGenerationCheckBoxDisabled(true);
        setInSessionUploadDisabled(true);
      } else if (
        currentScope === ScopeType.InSessionChat ||
        currentScope === ScopeType.InSessionImageChat
      ) {
        setInternetSearchCheckBoxValue(false);
        setImageGenerationCheckBoxValue(false);
      } else if (currentScope === ScopeType.LLMChat) {
        clearChat();
        clearTokenCount();
        setImageGenerationCheckBoxValue(false);
        setInternetSearchCheckBoxDisabled(false);
        setImageGenerationCheckBoxDisabled(false);
        setDocumentTranslationCheckBoxDisabled(false);
        setInSessionUploadDisabled(false);
      } else if (currentScope === ScopeType.ImageGeneration) {
        clearChat();
        clearTokenCount();
        setInternetSearchCheckBoxDisabled(true);
        setInternetSearchCheckBoxValue(false);
        setInSessionUploadDisabled(true);
        setImageGenerationCheckBoxValue(true);
        setDocumentTranslationCheckBoxValue(false);
        setDocumentTranslationCheckBoxDisabled(true);
      } else if (currentScope === ScopeType.DocumentTranslation) {
        setImageGenerationCheckBoxDisabled(true);
        setImageGenerationCheckBoxValue(false);
        setInternetSearchCheckBoxDisabled(true);
        setInternetSearchCheckBoxValue(false);
        setInSessionUploadDisabled(false);
      }
    }
  }, [currentScope]);

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (isSubmitting) return;
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (inputValue.trim()) {
        onsubmit();
      }
    }
  };

  const clearChat = () => {
    setChatMessages([]);
  };

  const clearTokenCount = () => {
    setTokenCount(0);
  };

  const makeApiRequest = async (question: string, id: string, isRegenerating: boolean = false) => {
    const newController = new AbortController();
    const accessToken = getAccessTokenDetails()
    const isLocalhost = window.location.href.startsWith("http://localhost");
    const signal = newController.signal;
    setController(newController);
    let history: IHistory[] = chatMessages
      .filter((a) => !(isRegenerating && a.id === id))
      .map((a) => ({
        Human: a.user === "" ? " " : a.user,
        AI:
          a.response.data.length > 0
            ? a.response.data[a.response.data.length - 1].text
            : " ",
      }));
    if (history.length === 0) {
      history = [{ Human: " ", AI: " " }];
    }

    const payLoadBody: any = {
      userId: user?.user_info.id,
      createdBy: user?.user_info.name,
      group: user?.departments.find( item => item.dpt === chatDepartment)?.grp,
      conversationId: id,
      sessionId: sessionID,
      message: {
        query: question,
        chatHistory: [...history],
      },
      overrides: {
        ...currentSettingsContext,
        KB_IDX:
          currentScope === ScopeType.InSessionChat
            ? filePath
            : selectedKnowledgeBase,
        contentType:
          currentScope === ScopeType.InSessionChat ? fileContentType : "",
        ...(currentScope === ScopeType.InternetChat && {
          numSearchResults: Number(
            currentInternetSettings.influenceSearchScope
          ),
        }),
      },
      scope: getScopeValue(currentScope),
    };

    if (selectedKnowledgeBase) {
      payLoadBody.overrides.scoreThreshold = scoreThreshold;
    }
    if (ScopeType.InSessionImageChat) {
      payLoadBody.overrides.imageBase64 = imageBase64;
    }

    let payLoad;
    let headers = {
      Accept: "application/json",
      "Content-Type": "application/json",
      ...(isLocalhost ? {} : { Authorization: bearer + accessToken?.accessToken })
    };
    if (currentScope === ScopeType.InternetChat || currentScope === ScopeType.ImageGeneration) {
      payLoad = {
        method: "POST",
        headers,
        body: JSON.stringify(payLoadBody),
        signal
      };
    } else {
      payLoad = {
        method: "POST",
        headers,
        body: JSON.stringify(payLoadBody)
      };
    }

    const onError = (err: any) => {
      setIsSubmitting(false);
      setChatMessages((prev) =>
        prev.map((item) =>
          item.id === id
            ? {
              ...item,
              response: {
                isLoading: false,
                data: [],
                streamData: [],
                isError: true,
                isStreaming: false,
                errorMsg: err.message
              },
            }
            : item
        )
      );
    };

    try {
      checkAndRenewTokens(oktaAuth, accessToken.userSessionExpiry, accessToken.accessTokenExpiry, onError)
      const response = await fetch(conversationUrl, payLoad);
      if (!response.ok) {
        const errortext =  JSON.parse(await response.text());
        throw new Error(errortext.error);
      }

      if (
        (currentScope === ScopeType.InSessionChat &&
          fileList.length > 0 &&
          fileContentType ===
          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet") ||
        currentScope === ScopeType.InternetChat ||
        currentScope === ScopeType.DatabaseChat ||
        currentScope === ScopeType.ImageGeneration
      ) {
        const data = await response.json();
        if (data?.data?.token_count !== undefined) {
          setTokenCount(prevCount => prevCount + data?.data?.token_count);
        }
        setIsSubmitting(false);
        setChatMessages((prev) =>
          prev.map((item) =>
            item.id === id
              ? {
                ...item,
                response: {
                  isLoading: false,
                  data: [
                    ...item?.response?.data,
                    {
                      text: data?.data?.answer,
                      source_documents: data?.data?.source_documents,
                      image_base64: data?.data?.image_base64
                        ? "data:image/jpg;base64," + data?.data?.image_base64
                        : "",
                    },
                  ],
                  streamData: [],
                  isError: false,
                  isStreaming: false
                }
              }
              : item
          )
        );
      } else {
        const reader = response.body?.getReader();
        const decoder = new TextDecoder();
        let receivedText = "";

        const processStream = ({ done, value }: any) => {
          if (done) {
            setIsSubmitting(false);
            const startIndex = receivedText.indexOf('{"source_documents":');
            const jsonString = receivedText.slice(startIndex);
            let resultString = "";

            let jsonData: any = {};
            if (startIndex !== -1) {
              try {
                jsonData = JSON.parse(jsonString);
                const jsonObjectLength = jsonString.length;
                resultString =
                  receivedText.slice(0, startIndex) +
                  receivedText.slice(startIndex + jsonObjectLength);
              } catch (error) {
                console.error("Invalid JSON string");
              }
            }
            if (jsonData.token_count !== undefined) {
              setTokenCount(prevCount => prevCount + jsonData.token_count);
            }
            if (currentScope === ScopeType.InSessionImageChat) {
              resultString = receivedText;
            }

            setChatMessages((prev) => {
              return prev.map((item) =>
                item.id === id
                  ? {
                    ...item,
                    response: {
                      isLoading: false,
                      data: [
                        ...item.response.data.filter(
                          (item) => item.text !== ""
                        ),
                        {
                          text: resultString,
                          source_documents: jsonData.source_documents
                            ? jsonData.source_documents
                            : [],
                        },
                      ],
                      streamData: [],
                      isStreaming: false,
                      isError: false,
                    },
                  }
                  : item
              );
            });
            return;
          }
          receivedText += decoder.decode(value, { stream: true });

          setChatMessages((prev) =>
            prev.map((item) =>
              item.id === id
                ? {
                  ...item,
                  response: {
                    isLoading: false,
                    data: [
                      ...item.response.data,
                      {
                        text: "",
                        source_documents: [],
                      },
                    ],
                    streamData: [
                      ...item.response.streamData,
                      {
                        text: receivedText,
                        source_documents: [],
                      },
                    ],
                    isStreaming: true,
                    isError: false,
                  },
                }
                : item
            )
          );

          if (!pauseRef.current) {
            reader?.read().then(processStream).catch(onError);
          } else {
            setIsSubmitting(false)
            pauseRef.current = false;

            setChatMessages((prev) => {
              return prev.map((item) =>
                item.id === id
                  ? {
                    ...item,
                    response: {
                      isLoading: false,
                      data: [
                        ...item.response.data.filter(
                          (item) => item.text !== ""
                        ),
                        {
                          text: receivedText,
                          source_documents: []
                        },
                      ],
                      streamData: [],
                      isStreaming: false,
                      isError: false,
                    },
                  }
                  : item
              );
            });
          }
        };


        reader?.read().then(processStream).catch(onError);
      }
    } catch (err: any) {
      setIsSubmitting(false);
      if (err.name === "AbortError") {
        console.log("ABORT ERROR")
      } else {
        onError(err);
      }
    }
  };


  const onsubmit = () => {
    if (textareaRef.current === null) return;
    setIsSubmitting(true);
    const userQuery = textareaRef.current.value;
    const uniqueId = uuidv4();
    setChatMessages((prev) => [
      ...prev,
      {
        id: uniqueId,
        user: userQuery,
        response: {
          isLoading: true,
          data: [],
          streamData: [],
          isError: false,
          isStreaming: false,
        },
      },
    ]);
    setInputValue("");
    textareaRef.current.style.height = "40px";
    setNewQuestionAsked(true);
    makeApiRequest(userQuery, uniqueId);
  };

  const handleRegenerate = (id: string, text: string) => {
    setIsSubmitting(true)
    let userQuery = "";
    setChatMessages((prev) =>
      prev.map((item) => {
        if (item.id === id) {
          userQuery = item.user;
          return {
            ...item,
            response: {
              isLoading: true,
              data: [...item.response.data],
              streamData: [],
              isError: false,
              isStreaming: false,
            },
          };
        } else {
          return item;
        }
      })
    );
    if (!text && currentScope === ScopeType.ImageGeneration) {
      text = userQuery;
    }
    text = chatMessages[chatMessages.length - 1].user;
    makeApiRequest(text, id, true);
  };


  const exportChat = () => {
    let exportText = "";
    chatMessages.forEach(({ user, response }) => {
      exportText += `User Prompt:\n${user}\n\n`;

      if (response.data.length === 1) {
        exportText += `MAIA Response:\n${response.data[0].text.replace(/\[\[\d+\]\]/g,'')}\n\n`;
      } else {
        response.data.forEach((message, index) => {
          exportText += `MAIA Response #${index + 1}:\n${message.text.replace(/\[\[\d+\]\]/g,'')}\n\n`;
        });
      }
    });

    const element = document.createElement("a");
    const file = new Blob([exportText], { type: "text/plain" });
    element.href = URL.createObjectURL(file);
    element.download = generateFileName();
    document.body.appendChild(element);
    element.click();
    document.body.removeChild(element);
  };

  const onInMemoryFileUpload = () => {
    if (currentScope === ScopeType.DocumentTranslation
      && uploadRefDocumentTranslation.current) {
      uploadRefDocumentTranslation.current.click();
    } else if (uploadRef.current) {
      uploadRef.current.click();
    }
  };

  const deleteFile = (actions: any) => {
    showDeleteConfirm(actions);
  };

  const handleFileChange: React.ChangeEventHandler<HTMLInputElement> = async (
    event
  ) => {
    if (event.target.files) {
      let files = [...event.target.files];
      const isUnder200MB = files[0].size <= maxTotalSize;
      if (!isUnder200MB) {
        if (uploadRef.current) {
          uploadRef.current.value = "";
        }
        message.error("File size must not exceed 200 MB.");
        return;
      }
      const newFiles: UploadFile[] = Array.from(event.target.files).map(
        (file) => ({
          uid: file.name,
          name: file.name,
          type: file.type,
          status: "uploading",
          url: URL.createObjectURL(file),
        })
      );
      const type: any = newFiles[0].type;

      if (
        type ===
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet" &&
        currentSettingsContext?.model === "Llama 3 70B Instruct"
      ) {
        const userConfirmed = await showConfirm();
        if (userConfirmed) {
          setResetModal(true);
        }
      }

      setInternetSearchCheckBoxDisabled(true);
      setCurrentInSessionFileType(type);
      setFileContentType(type);

      const currentScope = type.includes("image")
        ? ScopeType.InSessionImageChat
        : ScopeType.InSessionChat;

      setCurrentScope(currentScope);
      if (currentScope === ScopeType.InSessionImageChat) {
        setImageFile(newFiles[0]?.url);
        const imageBase64 = await convertBase64(event.target.files[0]);
        setImageBase64(imageBase64 as string);
      } else {
        setIsProgress(true);
        createSession(newFiles);
      }
      setFileList(newFiles);
    }
  };

  const clearInSessionChat = () => {
    setFileList([]);
    clearChat();
    clearTokenCount();
    setImageFile("");
    setImageBase64("");
  };

  const onHrCheckboxChange: CheckboxProps["onChange"] = (e) => {
    if (e.target.checked) {
      setInternetSearchCheckBoxDisabled(true);
      setInternetSearchCheckBoxValue(false);
      setInSessionUploadDisabled(true);
      setImageGenerationCheckBoxDisabled(true);
      setImageGenerationCheckBoxValue(false);
      setDocumentTranslationCheckBoxDisabled(true);
      setDocumentTranslationCheckBoxValue(false);
    }

    setInSessionUploadDisabled(e.target.checked);
    setHrCheckboxValue(e.target.checked);
  };

  const onInternetSearchChange: CheckboxProps["onChange"] = (e) => {
    if(!user?.internet_search_enabled){
      return;
    }
    if (e.target.checked) {
      setCurrentScope(ScopeType.InternetChat);
      clearInSessionChat();
    } else {
      setCurrentScope(ScopeType.LLMChat);
    }

    setInSessionUploadDisabled(e.target.checked);
    setInternetSearchCheckBoxValue(e.target.checked);
  };

  const onImageGenerationChange: CheckboxProps["onChange"] = (e) => {
    if (e.target.checked) {
      setCurrentScope(ScopeType.ImageGeneration);
      clearInSessionChat();
    } else {
      setCurrentScope(ScopeType.LLMChat);
    }

    setInSessionUploadDisabled(e.target.checked);
    setImageGenerationCheckBoxValue(e.target.checked);
  };

  const onDocumentTranslationChange: CheckboxProps["onChange"] = (e) => {
    if (e.target.checked) {
      setCurrentScope(ScopeType.DocumentTranslation);
    } else {
      setCurrentScope(ScopeType.LLMChat);
    }

    setDocumentTranslationCheckBoxValue(e.target.checked);
  };

  const handleUploadProgress = (file: UploadFile, percent: number) => {
    setFileList((prevList) =>
      prevList.map((item) =>
        item.uid === file.uid
          ? { ...item, percent, status: percent === 100 ? "done" : "uploading" }
          : item
      )
    );
  };

  const uploadProps: UploadProps = {
    fileList,
    accept: ".xls,.xlsx,.pdf,.doc,.docx,.ppt,.pptx,.txt",
    onRemove: (file) => {
      setFileList((prevList) =>
        prevList.filter((item) => item.uid !== file.uid)
      );
      if (file.type?.includes("image")) {
        setImageFile("");
      }
    },
    beforeUpload: (file) => {
      const isValidType =
        /\.(xls|xlsx|pdf|doc|docx|ppt|pptx|txt|png|jpg|jpeg)$/.test(file.name);
      if (!isValidType) {
        console.error(
          "Invalid file type. Only Excel, PDF, DOCX, PPTX, TXT, PNG, JPG and JPEG files are allowed."
        );
        return false;
      }
      return true;
    },
    progress: {
      strokeColor: {
        "0%": "#108ee9",
        "100%": "#87d068",
      },
      strokeWidth: 2,
      format: (percent) => `${percent}%`,
    },
    listType: "picture",
    showUploadList: {
      showRemoveIcon: true,
      showPreviewIcon: false,
    },
    itemRender: (originNode, file, currFileList, actions) => (
      <div className="flex flex-nowrap gap-2 pb-1.5 pt-[7px]">
        <div className="inline-block text-sm">
          <div className="overflow-hidden rounded-xl border">
            <div className="p-2 w-80 bg-white">
              <div className="flex flex-row items-center gap-2">
                <div className="h-10 w-10 shrink-0">
                  {file.type?.includes("image") ? (
                    <img
                      src={file.url}
                      alt="uploaded image appears here"
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <DocumentIcon className="h-10 w-10 text-blue-600" />
                  )}
                </div>
                <div className="flex-1 overflow-hidden">
                  <div className="truncate font-medium">{file.name}</div>
                </div>
                <button
                  className=" border-0 p-0.5"
                  onClick={() => deleteFile(actions)}
                >
                  <TrashIcon className="w-4 h-4" />
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>
    ),
  };

  const fetchSignedUrl = async (file: UploadFile) => {
    const payLoad = {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        sessionId: sessionID,
        userId: user?.user_info.id,
        fileName: file.name,
        contentType: file.type,
        category: "in-session",
        scope: 'upload'
      }),
    };

    let signedUrl = "";

    const onSuccess = async (data: any) => {
      signedUrl = data;
    };

    const onError = (err: any) => {
      message.error(err.message);
    };

    await fetchJSON(presignedUrl, payLoad, onSuccess, onError);
    return signedUrl;
  };

  const uploadFileToS3 = async (file: UploadFile, signedUrl: any) => {
    if (file.url) {
      const blob = await objectURLToBlob(file.url);
      try {
        const response = await fetch(signedUrl.presigned_url, {
          method: "PUT",
          body: blob,
        });
        if (!response.ok) {
          throw new Error("Failed to upload file.");
        }
        return response;
      } catch (error) {
        message.error(`Failed to upload file ${file.name}.`);
        throw error;
      }
    }
  };

  const clearTimeoutStatus = () => {
    if (timeoutId) {
      clearTimeout(timeoutId);
      timeoutId = null;
    }
  };

  const pollStatus = async () => {
    const url = `${createUploadRecordUrl}/${sessionID}`;
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data.data.status === "success") {
        message.success("Processing completed successfully");
        setIsProgress(false);
        clearTimeoutStatus();
      } else if (data.data.status === "error") {
        setIsProgress(false);
        clearTimeoutStatus();
      } else {
        timeoutId = setTimeout(pollStatus, 8000);
      }
    };

    const onError = (err: any) => {
      message.error(err.message);
      setIsProgress(false);
      clearTimeoutStatus();
    };

    fetchJSON(url, payLoad, onSuccess, onError);
  };

  const createKnowledgeBase = async (signedUrl: any) => {
    const payLoad = {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        userId: user?.user_info.id,
        userName: user?.user_info.name,
        group: user?.departments.filter( (item) => item.dpt ===  chatDepartment)[0]?.grp,
        sessionId: sessionID,
        category: "in-session",
        references: signedUrl.path,
      }),
    };
    const onSuccess = (data: any) => {
      pollStatus();
    };
    const onError = (err: any) => {
      message.error(err.message);
    };
    fetchJSON(knowledgeBaseUrl, payLoad, onSuccess, onError);
  };

  useEffect(() => {
    const uploadFiles = async () => {
      if (sessionID !== "") {
        let isXlsFile = false;
        let signedUrl: any;
        const uploadPromises = fileList.map(async (file) => {
          signedUrl = await fetchSignedUrl(file);
          setFilePath(signedUrl.path);
          isXlsFile = file.name.split(".")[1] === "xlsx" ? true : false;
          await uploadFileToS3(file, signedUrl);
        });
        await Promise.all(uploadPromises);
        if (isXlsFile) {
          setIsProgress(false);
        } else {
          createKnowledgeBase(signedUrl);
        }
      }
    };
    uploadFiles();
  }, [sessionID]);

  const createSession = async (file: UploadFile[]) => {
    const payLoad = {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        userId: user?.user_info.id,
        group: user?.departments.filter( (item) => item.dpt === chatDepartment)[0]?.grp,
        category: "in-session",
        references: file.map((file) => file.name),
      }),
    };
    const onSuccess = (data: any) => {
      setSessionID(data.id);
    };
    const onError = (err: any) => {
      message.error(err.message);
      setIsProgress(false);
      setFileList([]);
    };
    fetchJSON(createUploadRecordUrl, payLoad, onSuccess, onError);
  };

  const deleteAPI = async () => {
    const payLoad = {
      method: "DELETE",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        category: "in-session",
        userId: user?.user_info.id,
        sessionId: sessionID
      }),
    };

    const onSuccess = async (data: any) => {
      console.log(data);
    };

    const onError = (err: any) => {
      message.error(err.message);
    };

    await fetchJSON(knowledgeBaseUrl, payLoad, onSuccess, onError);
  };

  const showDeleteConfirm = (action?: any) => {
    confirm({
      title: "Are you sure you want to delete?",
      icon: <ExclamationCircleFilled />,
      content: "",
      async onOk() {
        const cancelButton = document.querySelector(
          ".ant-modal-confirm-btns .ant-btn.ant-btn-default"
        );
        if (cancelButton) {
          cancelButton.setAttribute("disabled", "true");
        }
        try {
          if (!imageFile) {
            await deleteAPI();
          }
          if (cancelButton) {
            cancelButton.removeAttribute("disabled");
          }
          action?.remove();
          setFileList([]);
          setImageFile("");
          setImageBase64("");
          setCurrentInSessionFileType("");
          setCurrentScope(ScopeType.LLMChat);
          clearChat();
          clearTokenCount();
          setInternetSearchCheckBoxDisabled(false);
          setImageGenerationCheckBoxDisabled(false);
          if (uploadRef.current) {
            uploadRef.current.value = "";
          }
          return Promise.resolve();
        } catch (error) {
          if (cancelButton) {
            cancelButton.removeAttribute("disabled");
          }
          return Promise.reject();
        }
      },
      onCancel() { },
    });
  };

  const onPause = () => {
    setIsSubmitting(false)
    pauseRef.current = true;
    if (currentScope === ScopeType.InternetChat || currentScope === ScopeType.ImageGeneration) {
      controller.abort()
      chatMessages.pop()
    }
  };

  /**
   * The following two useEffects are for the HR checkbox:
   * 
   * The first one grabs all KBs for this user when the KB dropdown changes.
   * The second one sets the default HR KB for this user (if it exists).
   *     - the default HR KB is then used to conditionally display the checkbox
   */
  useEffect(() => {
    if (user) {
      getAllKnowledgeBases();
    }
  }, [currentKnowledgeBase, user]);

  useEffect(() => {
    if (allKnowledgeBasesForThisUser instanceof Array && allKnowledgeBasesForThisUser.length > 0) {
      setHrDefaultKB(allKnowledgeBasesForThisUser.find(kb => kb.default === true && kb.grp_kb.includes("HR")));
    }
  }, [allKnowledgeBasesForThisUser]);

  /**
   * Drag and Drop Behavior for the in-session uploader
   *
   * If the user drags and drops some files on the file uploader icon:
   * This function programmatically calls the correct handleFileChange() method based on scope.
   *     - (handleFileChange() is the function used on both of our upload refs)
   * 
   * For translation, it calls handleFileChange() from inside the DocumentTranslationPanel component.
   * For in-session chat, it calls handleFileChange() from this component (ChatContainer)
   * 
   * Note that translation supports dropping multiple files, while in-session chat is reserved to a single file.
   * 
   * By calling handleFileChange() directly, we are skipping the step which opens the file dialog and prompts the user to select the file.
   */
  const handleFileDrop = (e: React.DragEvent) => {
    e.preventDefault();
    
    const files = Array.from(e.dataTransfer.files);
    const event = {
      target: {
        files: files
      }
    } as unknown as React.ChangeEvent<HTMLInputElement>;
    
    if (currentScope === ScopeType.DocumentTranslation) {
      if (documentTranslationPanelRef.current && uploadRefDocumentTranslation.current) {
        // Set the dropped files on to the document translation uploadRef
        uploadRefDocumentTranslation.current.files = e.dataTransfer.files;

        // Call handleFileChange from inside the DocumentTranslationPanel component
        documentTranslationPanelRef.current.handleFileChange(event);
      }
    }
    else {
      if (files.length > 1) {
        message.error("Please drag and drop only one file.")
        return;
      }

      if (uploadRef.current) {
        // Set the dropped files on to the uploadRef (<input> element)
        uploadRef.current.files = e.dataTransfer.files;
        handleFileChange(event);
      }
    }
  };

  return (
    <div className="flex h-full">
      <div className="mr-2">
        <SettingsPanel />
      </div>
      <div className="flex h-full max-w-full flex-1 flex-col overflow-hidden">
        <div className="relative h-full w-full flex-1 overflow-auto">
          <div className="flex h-full flex-col">
            <div className="w-full">
              <div className="mx-auto flex flex-1 gap-3 text-base max-w-3xl items-center justify-between border-b py-2">
                <div className="flex gap-3 items-center whitespace-nowrap">
                  {hrDefaultKB && (<Checkbox
                    onChange={onHrCheckboxChange}
                    checked={hrCheckboxValue}
                  >
                    HR
                  </Checkbox>)}
                  
                  {!user?.internet_search_enabled ? (
                    <Popover placement="topLeft" title={STATIC_MSG.internet_coming_soon_title} content={STATIC_MSG.internet_coming_soon_content}>
                      <Checkbox
                        disabled={true}
                      >
                        Internet search
                      </Checkbox>
                    </Popover>
                  ) : (
                    <Checkbox
                      onChange={onInternetSearchChange}
                      checked={internetSearchCheckBoxValue}
                      disabled={internetSearchCheckBoxDisabled}
                    >
                      Internet search
                    </Checkbox>
                  )}
                  {
                    // Display image generation checkbox based on flag
                    user?.image_generation_enabled ? (
                      <Checkbox
                        onChange={onImageGenerationChange}
                        checked={imageGenerationCheckBoxValue}
                        disabled={imageGenerationCheckBoxDisabled}
                      >
                        Image generation
                      </Checkbox>
                    ) : (
                      <></>
                    )
                  }
                  {
                    user?.translation_enabled && (
                      <Checkbox
                        onChange={onDocumentTranslationChange}
                        checked={documentTranslationCheckBoxValue}
                        disabled={documentTranslationCheckBoxDisabled}
                      >
                        Translation
                      </Checkbox>
                    )
                  }
                  <Text type="secondary" className="border-l pl-3">
                    Model : <Text>{currentSettingsContext?.model}</Text>
                  </Text>
                  {currentScope !== ScopeType.ImageGeneration &&
                    currentScope !== ScopeType.InSessionImageChat &&
                      currentSettingsContext.token_count_display === true && (
                      <Text type="secondary" className="border-l pl-3">
                      Tokens : <Text>{tokenCount}</Text>
                      </Text>)}
                </div>

                <div className="flex gap-3">
                  <Button
                    onClick={() => {
                      clearChat();
                      clearTokenCount();
                    }}
                    disabled={chatMessages.length === 0 || isSubmitting}
                  >
                    Clear
                  </Button>
                  <Tooltip title={tooltipContent.export} placement="bottom">
                    <Button
                      disabled={chatMessages.length === 0 || isSubmitting}
                      icon={<ArrowDownTrayIcon className="w-5 h-5" />}
                      onClick={exportChat}
                    />
                  </Tooltip>
                </div>
              </div>
            </div>
            <div className="flex-1 overflow-auto" ref={chatContainerDivRef} onScroll={handleScroll}>
              {chatMessages.map(({ id, user, response }, index) => (
                <React.Fragment key={id}>
                  {index == 0 ? (
                    <ChatQuestion text={user} imageFile={imageFile} />
                  ) : (
                    <ChatQuestion text={user} imageFile="" />
                  )}
                  <ChatAnswer
                    chatId={id}
                    isLoading={response.isLoading}
                    chatText={
                      response.isStreaming ? response.streamData : response.data
                    }
                    displayRegenerateButton={index === chatMessages.length - 1}
                    handleRegenerate={handleRegenerate}
                    hasError={response.isError}
                    isStreaming={response.isStreaming}
                    errorMsg={response.errorMsg}
                  />
                </React.Fragment>
              ))}
              <div ref={messagesEndRef} />
            </div>
            <div className="w-full mb-3">
              <div className="mx-auto flex flex-1 gap-3 text-base md:max-w-3xl lg:max-w-[40rem] xl:max-w-[48rem] relative">
                <div className="flex w-full flex-col gap-1.5 rounded-[26px] p-1.5 bg-secondary relative">
                  {isProgress && (
                    <div className="absolute top-0 left-0 w-full h-full flex items-center justify-center z-[1] bg-slate-200/[.5] rounded-[26px]">
                      <Spin
                        indicator={
                          <LoadingOutlined style={{ fontSize: 24 }} spin />
                        }
                      />
                    </div>
                  )}

                  <div className="flex items-end gap-1.5 md:gap-3.5">
                    <div className="ml-[5px] mb-[7px]">
                      <Tooltip
                        title={
                          currentScope === ScopeType.DocumentTranslation
                            ?
                            (
                              <div>
                                Supported file formats : 'pdf', 'docx', 'doc', 'xlsx', 'xls', 'pptx', 'ppt'
                                <br />
                                File size allowed : 20MB
                              </div>
                            )
                            :
                            (
                              <div>
                                Supported file formats : 'xlsx', 'pdf', 'docx',
                                'pptx', 'txt', 'png', 'jpg', 'jpeg', 'webp', 'gif'
                                <br />
                                File size allowed : 200MB
                                <br />
                                Note: xlsx file is not supported by llama model
                              </div>
                            )
                        }
                        className="w-5 h-5 cursor-pointer inline-block"
                      >
                        <button
                          className={`flex w-8 h-8 min-w-[32px] items-center justify-center cursor-pointer border-0 bg-transparent transition duration-500 hover:none ${inSessionUploadDisabled ? "disabled:opacity-30" : ""
                            }`}
                          onClick={onInMemoryFileUpload}
                          disabled={inSessionUploadDisabled}
                          draggable
                          onDrop={handleFileDrop}
                          onDragOver={(e) => e.preventDefault()}
                        >
                          <PaperClipIcon className="w-5 h-5" />
                        </button>
                      </Tooltip>
                    </div>
                    <div className="w-full">
                      <div>
                        {internetSearchCheckBoxValue && (
                          <div className="mb-3">
                            <InternetSearchSettings />
                          </div>
                        )}
                        <input
                          ref={uploadRef}
                          type="file"
                          accept=".xls,.xlsx,.pdf,.doc,.docx,.ppt,.pptx,.txt,.png,.jpg,.jpeg,.gif,.webp"
                          style={{ display: "none" }}
                          onChange={handleFileChange}
                        />
                        {documentTranslationCheckBoxValue && (
                          <div className="mb-3">
                            <DocumentTranslationPanel ref={documentTranslationPanelRef} uploadRef={uploadRefDocumentTranslation} />
                          </div>
                        )}
                        <Upload {...uploadProps} />
                      </div>

                      <textarea
                        ref={textareaRef}
                        rows={1}
                        placeholder="Enter your message here..."
                        className="resize-none m-0 w-full border-0 bg-transparent chat-textarea  max-h-[25dvh] max-h-52 py-2"
                        style={{ height: "40px" }}
                        onInput={handleTextareaInput}
                        onKeyDown={handleKeyDown}
                        value={inputValue}
                      ></textarea>
                    </div>

                    {(isSubmitting && user?.streaming_enabled) ? (
                      <Button
                        className="flex mr-[5px] mb-[7px] items-center justify-center focus:ring ring-accent  ring-l-none  cursor-pointer hover:brightness-110 bg-accent transition duration-500 text-white"
                        icon={<PauseCircleOutlined className="w-4 h-5" />}
                        onClick={onPause}
                        shape="circle"
                      />
                    ) : (
                      <Button
                        className="flex mr-[5px] mb-[7px] items-center justify-center focus:ring ring-accent  ring-l-none  cursor-pointer hover:brightness-110 bg-accent transition duration-500 text-white"
                        icon={<PaperAirplaneIcon className="w-5 h-5" />}
                        onClick={onsubmit}
                        disabled={!inputValue.trim() || isSubmitting}
                        shape="circle"
                      />
                    )
                    }

                  </div>
                </div>
              </div>
              <p className="text-xs text-center mt-2">AI models can make mistakes. Check important info.</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ChatContainer;