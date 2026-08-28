import React, { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import rehypeRaw from "rehype-raw";
import {
  Select,
  Button,
  notification,
  Spin,
  Collapse,
  Divider,
  Form,
  Flex,
  Modal,
  message,
  Tooltip,
  Input,
} from "antd";
import { useApp } from "../../../hooks/provider";
import UploadTool from "./tools/upload";
import { ITaskConfig, IToolsConfig } from "../../types";
import { bearer, fetchJSON, generateFileName, getAccessTokenDetails, getServerUrl, tooltipContent } from "../../utils";
import { Typography } from "antd";
import { ArrowDownTrayIcon } from "@heroicons/react/16/solid";
const { confirm } = Modal;

const { Title } = Typography;

interface Option {
  value: string;
  label: string;
}

interface FormItem {
  key: string;
  type: "select" | "upload" | "input";
  value: string;
  options?: Option[];
  name: string;
  taskID: string | undefined;
  toolID: string | undefined;
  label: string | undefined;
}

enum status {
  inProgress = "in progress",
  completed = "completed",
  error = "error",
}

const SessionView = () => {
  const { currentSession, workflowsDepartment, user, setSessions, sessions, setCurrentSession } = useApp();

  const serverUrl = getServerUrl();
  const executeUrl = `${serverUrl}/workflow/execute`;
  let retrieveResultUrl = `${serverUrl}/workflow/execution/result/${currentSession?.sk}`;

  const [form] = Form.useForm();
  const [formItems, setFormItems] = useState<FormItem[]>([]);
  const [formDisabled, setFormDisabled] = useState(false);
  const [isLoading, setLoading] = useState<boolean>(false);
  const [showOutView, setOutPutView] = useState<boolean>(false);
  const [result, setResult] = useState<any>([]);
  const [filePaths, setFilePaths] = useState<string[]>([]);
  const [isExecuteDisabled, setIsExecuteDisabled] = useState(true);

  const [pollingActive, setPollingActive] = useState(false);
  const pollingActiveRef = useRef(pollingActive);
  const [timeOutId, setTimeOutId] = useState<any>(null);
  const isUploadTool = useRef(false);

  useEffect(() => {
    isUploadTool.current = false;
    const initialFormItems: FormItem[] = [];
    const tasks = currentSession?.workflow?.tasks;
    tasks?.map((task: ITaskConfig) => {
      const tools = task.tools;
      const agents = task.agent;
      const taskID = task.sk;
      tools?.map((tool: IToolsConfig) => {
        const parameters = tool.parameters.dynamic_parameters;
        parameters.map((parameter: any) => {
          if (parameter.type === "upload") {
            isUploadTool.current = true;
          }
          initialFormItems.push({
            key: parameter.key,
            type: parameter.type,
            name: parameter.name,
            value: parameter.value,
            options: parameter?.options ? [...parameter.options] : [],
            taskID: taskID,
            toolID: tool.sk,
            label: task.name
          });
        });
      });
    });
    setFormItems(initialFormItems);
  }, [currentSession]);

  const onValuesChange = (changedValues: any) => {
    const updatedFormItems = formItems.map((item) => {
      if (changedValues[item.key] !== undefined) {
        return { ...item, value: changedValues[item.key] };
      }
      return item;
    });
    setFormItems(updatedFormItems);
  };

  useEffect(() => {
    setResult("");
    setFilePaths([]);
    getSessionResults();
  }, [currentSession]);

  const onFinish = async (values: any) => {
    console.log("Received values of form:", values);
    setFormDisabled(true);
    formItems.forEach((item: FormItem) => {
      const task = currentSession?.workflow?.tasks.find(
        (b) => b.sk === item.taskID
      );
      if (task) {
        const tool = task?.tools?.find((tool) => tool.sk === item.toolID);
        if (tool) {
          const paramIndex = tool.parameters.dynamic_parameters.findIndex(
            (param: any) => param.key === item.key
          );
          if (paramIndex !== -1) {
            tool.parameters.dynamic_parameters[paramIndex] = {
              ...tool.parameters.dynamic_parameters[paramIndex],
              value: item.type === 'upload' ? filePaths : values[item.key],
            };
          }
        }
      }
    });

    await executeWorkflow();
    setTimeout(() => {
      setPollingActive(true);
    }, 3000);
  };

  const executeWorkflow = async () => {
    setLoading(true);
    setOutPutView(true);

    const payLoad = {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        sessionId: currentSession?.sk,
        department: workflowsDepartment,
        userId: user?.user_info.id,
        metadata: {
          ...currentSession?.workflow,
          tasks: currentSession?.workflow?.tasks
            ?.filter(
              (task) =>
                !!task?.sk &&
                currentSession?.workflow?.taskOrder.includes(task?.sk)
            )
            .sort((a, b) =>
              a.sk && b.sk
                ? currentSession?.workflow?.taskOrder.indexOf(a.sk) -
                currentSession?.workflow?.taskOrder.indexOf(b.sk)
                : 0
            )
            .map((task) => task),
        },
        group: user?.departments.filter((item) => item.dpt === workflowsDepartment)[0]?.grp,
        updatedBy: user?.user_info.name,
      }),
    };
    const onSuccess = (data: any) => {
      if (data) {
        setLoading(true);
      }
    };

    const onError = (err: any) => {
      setLoading(false);
      setOutPutView(false);
      setFormDisabled(false);
      notification.error({
        message: "Execution Failed",
        description: "There was a problem executing the workflow.",
        placement: "bottomLeft"
      });
      console.error("There was a problem with the fetch operation:", err);
    };

    fetchJSON(
      executeUrl,
      payLoad,
      onSuccess,
      onError,
      true,
      workflowsDepartment,
      user
    );
  };

  const getSessionResults = async () => {
    setLoading(true);
    setOutPutView(true);
    setPollingActive(false);
    const payLoad = {
      method: "GET",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        switch (data.status) {
          case status.completed:
            setLoading(false);
            setResult(data.data);
            setFormDisabled(false);
            setPollingActive(false);
            setIsExecuteDisabled(false);
            break;
          case status.error:
            notification.info({
              message: data.message,
              placement: "bottomLeft"
            });
            setLoading(false);
            setFormDisabled(false);
            setIsExecuteDisabled(false);
            break;
          case status.inProgress:
            setPollingActive(true);
            setLoading(true);
            setFormDisabled(true);
            notification.info({
              message: data.message,
              placement: "bottomLeft"
            });
            break;
          default:
            setLoading(false);
            setFormDisabled(false);
            setIsExecuteDisabled(false);
            break;
        }
      } else {
        notification.info({
          message: data.message,
          placement: "bottomLeft"
        });
      }
    };

    const onError = (err: any) => {
      setLoading(false);
      setOutPutView(false);
      setFormDisabled(false);
      setPollingActive(false);
      notification.error({
        message: "Fetch Failed",
        description: "There was a problem fetching the workflow results.",
        placement: "bottomLeft"
      });
      console.error("There was a problem with the fetch operation:", err);
    };

    retrieveResultUrl = `${retrieveResultUrl}?department=${workflowsDepartment}&userId=${currentSession?.userId}`;

    fetchJSON(
      retrieveResultUrl,
      payLoad,
      onSuccess,
      onError,
      true,
      workflowsDepartment,
      user
    );
  };

  useEffect(() => {
    pollingActiveRef.current = pollingActive;
    if (pollingActiveRef.current) {
      startPolling();
    } else {
      clearTimeout(timeOutId);
    }
  }, [pollingActive]);

  const pollAPI = async (
    retrieveResultUrl: any,
    payLoad: any,
    onSuccess: any,
    onError: any
  ) => {
    let count = 0;
    const poll = async () => {
      if (!pollingActiveRef.current) {
        clearTimeout(timeOutId);
        return;
      }

      if (count >= 30) {
        clearTimeout(timeOutId);
        return;
      }

      try {
        let url = new URL(retrieveResultUrl);
        let params = new URLSearchParams(url.search);
        if (
          workflowsDepartment &&
          !workflowsDepartment.toLowerCase().includes("default")
        ) {
          params.set("group", user?.departments.filter((item) => item.dpt === workflowsDepartment)[0]?.grp || "");
          params.set("department", workflowsDepartment);
          params.set("userId", user?.user_info.id || "");
          url.search = params.toString();
        }
        const response = await fetch(url, payLoad);
        const data = await response.json();
        if (data.isResultPresent) {
          onSuccess(data);
          setPollingActive(false);
          clearTimeout(timeOutId);
          return;
        } else {
          count++;
          const timeoutid = setTimeout(poll, 10000);
          setTimeOutId(timeoutid);
        }
      } catch (error) {
        onError(error);
        clearTimeout(timeOutId);
      }
    };
    await poll();
  };

  const startPolling = async () => {
    setLoading(true);
    setOutPutView(true);
    const isLocalhost = window.location.href.startsWith("http://localhost")
    const accessToken = getAccessTokenDetails()
    const payLoad = {
      method: "GET",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        ...(isLocalhost ? {} : { Authorization: bearer + accessToken?.accessToken })
      },
    };

    const onSuccess = (data: any) => {
      if (data.data) {
        setResult(data.data);
        setLoading(false);
        setPollingActive(false);
        setFormDisabled(false);
      } else {
        notification.info({
          message: "No session history found",
          placement: "bottomLeft"
        });
      }
    };

    const onError = (err: any) => {
      setLoading(false);
      setOutPutView(false);
      setFormDisabled(false);
      notification.error({
        message: "Fetch Failed",
        description: "There was a problem fetching the workflow results.",
        placement: "bottomLeft"
      });
      console.error("There was a problem with the fetch operation:", err);
    };

    pollAPI(retrieveResultUrl, payLoad, onSuccess, onError);
  };

  const isValidImageUrl = (url: string) => {
    try {      
      // Check if URL is too long (adjust max length as needed)
      if (url.length > 2048) {
        return false;
      }
      
      let parsedUrl = new URL(url);
      
      // Check if it's HTTP or HTTPS
      if (!['http:', 'https:'].includes(parsedUrl.protocol)) {
        return false;
      }

      // Check if the origin is *.s3.amazonaws.com
      if (!parsedUrl.hostname.endsWith('.s3.amazonaws.com')) {
        return false;
      }
      
      return true;
    
    } catch (_) {
      return false;
    }
  }

  const taskOutput = (result.tasks_outputs || []).map(
    (task: any, index: number) => {
      return (
        <>
          <Divider orientation="left" orientationMargin="0">
            Task {index + 1}
          </Divider>
          <h3 className="text-sm font-semibold leading-7 text-gray-900">
            Description
          </h3>
          <p className="mt-1 text-sm leading-6 text-gray-500">
            {task.description}
          </p>

          <h3 className="text-sm font-semibold leading-7 text-gray-900">
            Summary
          </h3>
          <p className="mt-1 text-sm leading-6 text-gray-500">{task.summary}</p>

          <h3 className="text-sm font-semibold leading-7 text-gray-900">
            Output
          </h3>
          <ReactMarkdown
            className="mt-1 text-sm leading-6 text-gray-500 revert-all"
            rehypePlugins={[rehypeRaw]}
            children={task.exported_output}
          ></ReactMarkdown>
        </>
      );
    }
  );

  useEffect(() => {
    if (filePaths.length > 0) {
      setIsExecuteDisabled(false);
    } else {
      setIsExecuteDisabled(true);
    }
  }, [filePaths]);

  const deleteSession = async (id: string) => {
    const payLoad = {
      method: "DELETE",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        const updateSession = sessions?.filter(item => item.sk !== currentSession?.sk) || [];
        if (updateSession) {
          setSessions(updateSession);
          setCurrentSession(null)
        }
        notification.success({
          message: "Session deleted successfully",
        });

      } else {
        notification.error({
          message: "Failed to delete session",
        });
      }
    };

    const onError = (err: any) => {
      notification.error({
        message: "Failed to delete session",
      });
    };

    fetchJSON(
      `${serverUrl}/session/${id}?userId=${currentSession?.userId}`,
      payLoad,
      onSuccess,
      onError,
      true,
      workflowsDepartment,
      user
    );
  };

  const deleteData = async () => {
    confirm({
      title: "Delete",
      content: "Are you sure want to delete?",
      okText: "Delete",
      okType: "danger",
      cancelText: "Cancel",
      async onOk() {
        await deleteSession(currentSession?.sk || "");
      },
      onCancel() {
        console.log("Cancel");
      },
    });
  };

  const exportChat = () => {
    let exportText = "";
    if (result) {
      exportText = result.final_output;
    }
    const element = document.createElement("a");
    const file = new Blob([exportText], { type: "text/plain" });
    element.href = URL.createObjectURL(file);
    element.download = generateFileName("Matrix");
    document.body.appendChild(element);
    element.click();
    document.body.removeChild(element);
  };

  return (
    <>
      <Flex gap="middle" align="start" justify="space-between">
        <Title level={4} className="capitalize">
          {currentSession?.name}
        </Title>
        {currentSession?.userId === user?.user_info.id && (
          <Button danger onClick={deleteData} disabled={isLoading}>Delete</Button>
        )}
      </Flex>

      <Form
        form={form}
        onFinish={onFinish}
        layout="vertical"
        onValuesChange={onValuesChange}
        disabled={formDisabled}
      >
        {formItems.map((item: FormItem) => (

          <Form.Item
            key={item.key}
            name={item.key}
            label={item.type === "upload" ? item.label : item.name}
            rules={[
              {
                required: true,
                message:
                  item.type === "upload"
                    ? `${item.name} is required`
                    : "File is required",
                validator: () =>
                  item.type === "upload" && filePaths.length === 0
                    ? Promise.reject(new Error(`File is is required`))
                    : Promise.resolve(),
              },
            ]}
            initialValue={item.value}
          >
            {item.type === "select" && item.options ? (
              <Select>
                {item.options.map((option) => (
                  <Select.Option key={option.value} value={option.value}>
                    {option.label}
                  </Select.Option>
                ))}
              </Select>
            ) : item.type === "upload" ? (
              <UploadTool
                taskId={item.taskID || ""}
                setPath={(data) => {
                  if (filePaths.indexOf(data) == -1) {
                    // append only if the path is not previously added to filepaths
                    setFilePaths((existingPaths) => [...existingPaths, data]);
                  }
                }}
                onDeleteFile={(data) => {
                  setFilePaths((existingPaths) =>
                    existingPaths.filter((path) => !path.includes(data))
                  );
                }}
              />
            ) : item.type === "input" ? (
              <Input/>
            ) : null}
          </Form.Item>
        ))}
        {currentSession?.userId === user?.user_info.id && (
          <Form.Item>
            <Button
              type="primary"
              htmlType="submit"
              disabled={isExecuteDisabled}
              className={`transition-opacity ${isExecuteDisabled
                  ? "opacity-50 cursor-not-allowed"
                  : "opacity-100 cursor-pointer"
                }`}
            >
              Execute
            </Button>
          </Form.Item>
        )}
      </Form>
      {showOutView && (
        <div>
          {isLoading && (
            <div
              className="w-full flex items-center justify-center"
              style={{ height: "calc(100% - 134px" }}
            >
              <Spin size="large"></Spin>
            </div>
          )}
          {!isLoading && result && (
            <div className="mt-4 p-5">

              <Flex gap="middle" align="start" justify="space-between">
                <h3 className="text-sm font-semibold leading-7 text-gray-900">
                  Result
                </h3>
                <Tooltip title={tooltipContent.export} placement="bottom">
                  <Button
                    icon={<ArrowDownTrayIcon className="w-5 h-5" />}
                    onClick={exportChat}
                  />
                </Tooltip>
              </Flex>



              {isValidImageUrl(result.final_output) ? (
                <img 
                  src={result.final_output} 
                  alt="Generated image" 
                  className="max-w-full h-auto"
                />
              ) : (
              <ReactMarkdown
                className="revert-all"
                rehypePlugins={[rehypeRaw]}
                children={result.final_output}
              ></ReactMarkdown>
              )}

              <Collapse
                items={[
                  {
                    key: "1",
                    label: "Task Output",
                    children: <div>{taskOutput}</div>,
                  },
                ]}
              ></Collapse>
            </div>
          )}
        </div>
      )}
    </>
  );
};

export default SessionView;