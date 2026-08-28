import { useEffect, useRef, useState } from "react";
import { Divider, Flex, Select, Space, Typography, notification } from "antd";
import { fetchJSON, getMaiaServerUrl, tooltipContent } from "../../utils";
import { message, Tooltip } from "antd";
import {
  PlusIcon,
  TrashIcon,
  CircleStackIcon,
  DocumentTextIcon,
  FolderArrowDownIcon,
  XMarkIcon,
} from "@heroicons/react/24/outline";
import { LaunchButton } from "../../atoms";
import {
  ScopeType,
  useCurrentSettings,
} from "../../../hooks/ChatContextProvider";
import CreateKnowledgeBaseModal from "./DocumentKnowledgeBase/create";
import DeleteKnowledgeBaseModal from "./DocumentKnowledgeBase/delete";
import { useConfirm } from "../../../hooks/ConfirmContext";
import { useApp } from "../../../hooks/provider";
import KBFileListModal from "./DocumentKnowledgeBase/kbFileLists";
import { NotificationType } from "../../types";

const { Title } = Typography;

let onProgressKB: { knowledgeBaseName: string; fileName: [] }[] = [];

const AdminPanel = () => {
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [showFilelistModal, setShowFileListModal] = useState(false);
  const [isFileListBtnDisabled, setFileListBtnDisabled] = useState(true);
  const fileListTooltipContent = isFileListBtnDisabled
    ? tooltipContent.kbfilesListDisabled
    : tooltipContent.kbfilesListEnabled;
  const [selectDisabled, setSelectDisabled] = useState<boolean>(false);
  const [knowledgeBase, setKnowledgeBase] = useState<Record<string, any>>([]);
  const [previousChatDepartment, setPreviousChatDepartment] = useState<string>("");
  const {
    currentKnowledgeBase,
    setCurrentKnowledgeBase,
    setInteractedWithChat,
    setSelectedKnowledgeBase,
    setCurrentScope,
    currentScope,
    selectedKnowledgeBase,
    currentSettingsContext,
    hrCheckboxValue,
    hrDefaultKB,
  } = useCurrentSettings();
  const { setAppLoading } = useApp();

  const { showConfirm, setResetModal } = useConfirm();
  const { user, allChatDepartment, chatDepartment, setChatDepartment } =
    useApp();

  const [api, contextHolder] = notification.useNotification();
  const isFirstRun = useRef(true);

  const openNotification = (status: NotificationType, popUpTitle: string, popUpmsg:string, knowledgeName?: string) => {
    api[status]({
      message: popUpTitle,
      description: popUpmsg,
      placement: "bottomLeft",
      duration: 0,
    })
  };

  const serverUrl = getMaiaServerUrl();
  const knowledgeBaseUrl = `${serverUrl}/knowledge-base`;

  let timeoutId: ReturnType<typeof setTimeout> | null = null;

  useEffect(() => {
    if (currentKnowledgeBase) {
      setKnowledgeBase(currentKnowledgeBase);
    }
  }, [currentKnowledgeBase]);

  useEffect(() => {
    if (currentScope) {
      if (
        currentScope === ScopeType.InternetChat ||
        currentScope === ScopeType.InSessionChat ||
        currentScope === ScopeType.ImageGeneration
      ) {
        setSelectedKnowledgeBase("");
        setSelectDisabled(true);
      }
      if (currentScope === ScopeType.LLMChat) {
        setSelectDisabled(false);
      }
    }
  }, [currentScope]);

  /**
   * HR checkbox behavior for KB selector.
   * When checked:
   *   - Save the previous chatDepartment so we can set it back when the HR checkbox is unchecked
   *   - Disable the KB selector
   *   - Set the default HR KB as the selected KB
   *   - Set scope to KnowledgeChat
   * When unchecked:
   *   - Set chatDepartment to its previous value
   *   - Enable/Reinitialize the KB selector
   *   - Set scope to LLMChat
   */
  useEffect(() => {
    if (hrCheckboxValue) {
      setSelectDisabled(true);
      setPreviousChatDepartment(chatDepartment);
      setChatDepartment(user?.departments.find(dept => dept?.grp_kb === "HR")?.dpt ?? chatDepartment);
      setSelectedKnowledgeBase(hrDefaultKB?.index);
      setCurrentScope(ScopeType.KnowledgeChat);
    } else {
      setChatDepartment(previousChatDepartment);
      setSelectedKnowledgeBase("");
      setSelectDisabled(false);
      setCurrentScope(ScopeType.LLMChat);
    }
  }, [hrCheckboxValue]);

  const handleSelectedKBClear = () => {
    setInteractedWithChat(true);
    setSelectedKnowledgeBase("");
    setCurrentScope(ScopeType.LLMChat);
  };

  const handleKBChange = async (value: string) => {
    if (value === undefined) {
      setFileListBtnDisabled(true);
      return;
    }

    const selectedKB = knowledgeBase.find((item: any) => item.index === value);
    if(selectedKB.typ === "Documents"){
      setFileListBtnDisabled(false);
    }
    else{
      setFileListBtnDisabled(true);
    }

    if (
      selectedKB.typ === "Database" &&
      currentSettingsContext?.model === "Llama 3 70B Instruct"
    ) {
      const userConfirmed = await showConfirm();
      if (userConfirmed) {
        setResetModal(true);
        return;
      }
    }
    if (value) {
      setInteractedWithChat(true);
      setSelectedKnowledgeBase(
        selectedKB.typ === "Database" ? selectedKB.index_name : value
      );
      knowledgeBase?.map((item: any) => {
        if (item.index === value) {
          if (item.typ === "Database") {
            setCurrentScope(ScopeType.DatabaseChat);
          } else if (item.typ === "Documents") {
            setCurrentScope(ScopeType.KnowledgeChat);
          }
        }
      });
    }
  };

  const handleCreateKnowledgeBase = (values: any) => {
    openNotification("info", "Upload in progress", "Your document(s) are being processed and will be available within a few minutes.");
    createKnowledgeBase(values);
  };

  const clearTimeoutStatus = () => {
    if (timeoutId) {
      clearTimeout(timeoutId);
      timeoutId = null;
    }
  };

  const createKnowledgeBase = async (values: any) => {
    console.log(values);
    const formValues = values.formValues;
    const payLoad = {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        userId: user?.user_info.id,
        group: user?.departments.find((dept) => dept.dpt === chatDepartment)
          ?.grp,
        knowledgeBaseName: formValues.name,
        references:
          values.documentContext === "document"
            ? values.signedUrl.path
            : formValues.url,
        chunkSize: formValues.chunkSize,
        chunkOverlap: formValues.chunkOverlap,
        sessionId: values.sessionID,
        category:
          values.documentContext === "document"
            ? "document"
            : "internet-search",
        ocr: values.documentContext === "document" ? values.ocrChecked : false,
        default:
          values.documentContext === "document" ? values.defaultChecked : false,
      }),
    };
    const onSuccess = (data: any) => {
      onProgressKB = [
        ...onProgressKB,
        { knowledgeBaseName: formValues.name, fileName: values.fileName },
      ];
      pollStatus(values);
    };
    const onError = (err: any) => {
      message.error(err.message);
    };
    fetchJSON(values.knowledgeBaseUrl, payLoad, onSuccess, onError);
  };

  const pollStatus = async (values: any) => {
    const url = `${values.uploadRecordUrl}/${values.sessionID}`;
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data.data.status === "success") {
        const completedKBIndex = onProgressKB.findIndex((item) =>
          item.fileName.some((fname) => data.data.fileName.includes(fname))
        );

        if (completedKBIndex !== -1) {
          const completedKB = onProgressKB[completedKBIndex];
          openNotification("success", "Success", completedKB.knowledgeBaseName+ " processed successfully.")
          onProgressKB.splice(completedKBIndex, 1);
        } else {
          openNotification("success", "Success", "Index processed successfully.")
        }

        fetchKB();
        clearTimeoutStatus();
      } else if (data.data.status === "error") {
        const failedKBIndex = onProgressKB.findIndex((item) =>
          item.fileName.some((fname) => data.data.fileName.includes(fname))
        );

        if (failedKBIndex !== -1) {
          const failedKB = onProgressKB[failedKBIndex];
          openNotification("error", "Error", "Failed to process "+failedKB.knowledgeBaseName)

          onProgressKB.splice(failedKBIndex, 1);
        } else {
          openNotification("error", "Error", "Failed to process Index")
        }
        clearTimeoutStatus();
      } else {
        timeoutId = setTimeout(() => pollStatus(values), 8000);
      }
    };

    const onError = (err: any) => {
      message.error(err.message);
      clearTimeoutStatus();
    };

    fetchJSON(url, payLoad, onSuccess, onError);
  };

  const fetchKB = async (skipLoading: boolean = false) => {
    const url = `${knowledgeBaseUrl}?groups=${
      user?.departments.find((item) => item.dpt === chatDepartment)?.grp
    }`;
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        setCurrentKnowledgeBase(data);
      } else {
        message.error(data.message);
      }
      if (!skipLoading) {
        setAppLoading(false);
      }
    };
    const onError = (err: any) => {
      message.error(err.message);
      if (!skipLoading) {
        setAppLoading(false);
      }
    };
    fetchJSON(url, payLoad, onSuccess, onError);
  };

  const handleDeptChange = (value: string) => {
    setChatDepartment(value);
    setSelectedKnowledgeBase("");
    setInteractedWithChat(true);
    setCurrentScope(ScopeType.LLMChat);
    setFileListBtnDisabled(true);
  };

  useEffect(() => {
    

  if (chatDepartment !== "") {
    if (isFirstRun.current) {
      isFirstRun.current = false;
      fetchKB(true);
    } else {
      setAppLoading(true);
      fetchKB();
    }
  }
  }, [chatDepartment]);

  const showFileListClicked = async () => {
    setShowFileListModal(true);
  };

  return (
    <div>
      {contextHolder}
      <Title level={4}>Knowledge Base</Title>

      <Flex gap="small" vertical>
        <Tooltip title={tooltipContent.selectDepartment}>
          <Select
            placeholder="Department"
            onChange={handleDeptChange}
            value={chatDepartment}
            disabled={selectDisabled}
          >
            {allChatDepartment?.map((value) => (
              <Select.Option key={value} value={value}>
                {value}
              </Select.Option>
            ))}
          </Select>
        </Tooltip>

        <Tooltip title={tooltipContent.selectKnowledgeBase}>
          <Select
            placeholder="Select a knowledge base"
            showSearch
            allowClear={{
              clearIcon: <XMarkIcon className="w-4 h-4 text-blue-500" />,
            }}
            onClear={handleSelectedKBClear}
            onChange={handleKBChange}
            value={
              selectedKnowledgeBase === "" ? undefined : selectedKnowledgeBase
            }
            disabled={selectDisabled}
            optionLabelProp="label"
            className="kb-select"
          >
            {knowledgeBase.length > 0 &&
              knowledgeBase
                ?.filter(
                  (kb: any) =>
                    kb.group ===
                    user?.departments.find(
                      (dept) => dept.dpt === chatDepartment
                    )?.grp
                )
                .map((item: any) => (
                  <Select.Option
                    key={item.index}
                    value={item.index}
                    label={`${item.index_name}`}
                    data={item}
                    title={`${item.department}: ${item.index_name}`}
                  >
                    <Space>
                      {item.typ === "Database" && (
                        <CircleStackIcon className="w-5 h-5 text-blue-500" />
                      )}
                      {item.typ === "Documents" && (
                        <DocumentTextIcon className="w-5 h-5" />
                      )}
                      <span>{item.index_name}</span>
                    </Space>
                  </Select.Option>
                ))}
          </Select>
        </Tooltip>

        <div className="flex gap-2">
          <span className="flex items-center text-xs">
            <DocumentTextIcon className="w-4 h-4" />
            Documents
          </span>
          <span className="flex items-center text-xs">
            <CircleStackIcon className="w-4 h-4 text-blue-500" />
            Database
          </span>
          <span className="flex items-center ml-auto">
            <button
              className="flex w-8 h-8 min-w-[32px] items-center justify-center cursor-pointer border-0 bg-transparent transition duration-500 hover:none"
              onClick={() => {
                showFileListClicked();
              }}
              disabled={isFileListBtnDisabled}
            >
              <Tooltip
                title={fileListTooltipContent}
                className={
                  "w-5 ml-1 mb-1 h-5 cursor-pointer inline-block  " +
                  (isFileListBtnDisabled ? "opacity-50" : "")
                }
              >
                <FolderArrowDownIcon className="w-4 h-4 text-blue-500" />
              </Tooltip>
            </button>
          </span>
        </div>
        {user?.departments.filter((item) => item.dpt === chatDepartment)[0]
          ?.isAdmin && (
          <>
            <div className="grid gap-4 grid-cols-2">
              <LaunchButton
                className="text-sm p-2 px-3 flex items-center justify-center"
                onClick={() => {
                  setShowCreateModal(true);
                }}
              >
                {" "}
                <PlusIcon className="w-5 h-5 inline-block mr-1" />
                Create
              </LaunchButton>
              <LaunchButton
                className="text-sm p-2 px-3 flex items-center justify-center"
                onClick={() => {
                  setShowDeleteModal(true);
                }}
              >
                {" "}
                <TrashIcon className="w-5 h-5 inline-block mr-1" />
                Delete
              </LaunchButton>
            </div>
          </>
        )}
        {user?.departments.filter((item) => item.dpt === chatDepartment)[0]
          ?.isAdmin && <Divider plain style={{ margin: "10px 0" }}></Divider>}
      </Flex>
      {user?.departments.filter((item) => item.dpt === chatDepartment)[0]
        ?.isAdmin &&
        showCreateModal && (
          <CreateKnowledgeBaseModal
            open={showCreateModal}
            onCancel={() => {
              setShowCreateModal(false);
            }}
            onConfirm={(values) => {
              setShowCreateModal(false);
              handleCreateKnowledgeBase(values);
            }}
          />
        )}

      {user?.departments.filter((item) => item.dpt === chatDepartment)[0]
        ?.isAdmin &&
        showDeleteModal && (
          <DeleteKnowledgeBaseModal
            open={showDeleteModal}
            onCancel={() => {
              setShowDeleteModal(false);
            }}
          />
        )}

      {showFilelistModal && (
        <KBFileListModal
          open={showFilelistModal}
          onCancel={() => {
            setShowFileListModal(false);
          }}
        />
      )}
    </div>
  );
};

export default AdminPanel;
