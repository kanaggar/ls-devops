import React, { useEffect, useState } from "react";
import { InformationCircleIcon, PlusIcon } from "@heroicons/react/24/outline";
import { Card, LaunchButton } from "../../atoms";
import { Spin, message } from "antd";
import { useApp } from "../../../hooks/provider";
import { fetchJSON, getServerUrl, timeAgo, truncateText } from "../../utils";
import { ITaskConfig, ITaskCreation } from "../../types";
import TaskConfig from "./taskConfig";
import DepartmentConfig from "./departmentConfig";

const TasksView = () => {
  const [formDisabled, setFormDisabled] = React.useState(false);

  const { user, tasks, updateTaskData, tools, agents, setTasks, workflowsDepartment, setCurrentSession } = useApp();
  const serverUrl = getServerUrl();
  const listTasksUrl = `${serverUrl}/tasks`;
  const tasksUrl = `${serverUrl}/task`;

  const [selectedTask, setSelectedTask] = React.useState<ITaskConfig | null>(
    null
  );

  const [showNewTaskModal, setShowNewTaskModal] = useState(false);
  const [isNewForm, setIsNewForm] = useState(true)
  const [isLoading, setIsLoading] = useState(false);

  const fetchTasks = () => {
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        const availableTasks = data.data.filter(
          (item: ITaskConfig) => !item.isDeleted
        );
        setTasks(availableTasks);
        setIsLoading(false);
      } else {
        message.error(data.message);
      }
    };
    const onError = (err: any) => {
      message.error(err.message);
      setIsLoading(false);
    };

    fetchJSON(listTasksUrl, payLoad, onSuccess, onError, true, workflowsDepartment, user);
  };

  const saveTask = (task: ITaskCreation) => {
    task.tools = (task.tools || []).map((tool: string) => JSON.parse(tool));
    const agentName = agents?.find(agent => agent.sk == task.agentId)?.name
    if (agentName) {
      task.agentName = agentName
    }
    const payLoad = {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        userEmail: user?.user_info.id,
        ...task,
        group: user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.grp,
        createdBy: user?.user_info.name,
      }),
    };

    const onSuccess = (data: any) => {
      if (data && data.message) {
        getTask(data.data, data.message);
      } else {
        message.error(data.message);
      }
    };
    const onError = (err: any) => {
      setFormDisabled(false);
      message.error(err.message);
    };
    fetchJSON(tasksUrl, payLoad, onSuccess, onError);
  };

  const getTask = (taskID: string, messageValue: string) => {
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        message.success(messageValue);
        updateTaskData(data.data);
      } else {
        message.error(data.message);
      }
      setShowNewTaskModal(false);
      setFormDisabled(false);
    };
    const onError = (err: any) => {
      message.error(err.message);
    };

    fetchJSON(`${tasksUrl}/${taskID}`, payLoad, onSuccess, onError, true, workflowsDepartment, user);
  };

  const updateTask = (task: ITaskCreation) => {
    task.tools = (task.tools || []).map((tool: string) => JSON.parse(tool));
    const agentName = agents?.find(agent => agent.sk == task.agentId)?.name
    if (agentName) {
      task.agentName = agentName
    }
    const payLoad = {
      method: "PUT",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        ...task,
        group: selectedTask?.pk,
        updatedBy: user?.user_info.name
      }),
    };

    const url = `${tasksUrl}/${selectedTask?.sk}`;

    const onSuccess = (data: any) => {
      if (data && data.message) {
        getTask(data.data, data.message);
      } else {
        message.error(data.message);
      }
      setShowNewTaskModal(false);
      setFormDisabled(false);
    };
    const onError = (err: any) => {
      setFormDisabled(false);
      message.error(err.message);
    };
    fetchJSON(url, payLoad, onSuccess, onError);
  };

  const taskRows = (tasks || []).filter(item => item.pk === user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.grp).map((task: ITaskConfig, i: number) => {
    return (
      <div key={"taskRow" + i} style={{ width: "200px" }}>
        <Card
          className="h-full p-2 cursor-pointer"
          title={truncateText(task.name, 25)}
          onClick={() => {
            setSelectedTask(task);
            setShowNewTaskModal(true);
            setIsNewForm(false)
          }}
        >
          <div style={{ minHeight: "65px" }} className="my-2 break-words">
            {truncateText(task.description || "", 65)}
          </div>
          <div
            onMouseEnter={(e) => {
              e.stopPropagation();
            }}
            className="mt-2 flex items-center justify-between "
          >
            {/* <div className="text-xs">{timeAgo(task.updatedAt || "")}</div> */}
            {/* <div
              role="button"
              className="text-accent text-xs inline-block hover:bg-primary p-2 rounded"
              onClick={(e) => {
                e.stopPropagation();
              }}
            >
              <Tooltip title="Delete">
                <TrashIcon className="w-5, h-5 cursor-pointer inline-block" />
              </Tooltip>
            </div> */}
          </div>
        </Card>
      </div>
    );
  });


  return (
    <div className="text-primary">
      <div className="mb-2 relative">
        <div className="flex mt-2 pb-2 mb-2 border-b">
          <div className="flex-1 font-semibold mb-2 ">
            {" "}
            Tasks ({taskRows.length}){" "}
          </div>
          <span className="mr-2">
            <DepartmentConfig />
          </span>
          {user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.isAdmin && (
            <LaunchButton
              className="text-sm p-2 px-3  w-36 h-10"
              onClick={() => {
                setSelectedTask(null);
                setShowNewTaskModal(true);
                setFormDisabled(false);
                setIsNewForm(true)
              }}
            >
              {" "}
              <PlusIcon className="w-5 h-5 inline-block mr-1" />
              New Task
            </LaunchButton>)
          }
        </div>
      </div>

      {isLoading && (
        <div className="h-full flex items-center justify-center">
          <Spin tip="Loading" size="large">
            <div className="content" />
          </Spin>
        </div>
      )}

      {tasks && tasks.length === 0 && !isLoading && (
        <div className="text-sm border mt-4 rounded text-secondary p-2">
          <InformationCircleIcon className="h-4 w-4 inline mr-1" />
          No tasks found. Please create a new task.
        </div>
      )}

      {tasks && tasks.length > 0 && !isLoading && (
        <div className="w-full  relative">
          <div className="flex flex-wrap gap-3">{taskRows}</div>
        </div>
      )}

      {showNewTaskModal && (
        <TaskConfig
          open={showNewTaskModal}
          config={selectedTask || null}
          onCancel={() => {
            setSelectedTask(null);
            setShowNewTaskModal(false);
            setFormDisabled(false);
            setIsNewForm(true)
          }}
          onConfirm={(data: ITaskConfig, isTouched) => {
            if (isTouched) {
              setFormDisabled(true);
              if (selectedTask?.sk && user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.isAdmin) {
                updateTask(data as unknown as ITaskCreation);
                setIsNewForm(true)
              } else {
                saveTask(data as unknown as ITaskCreation);
                setIsNewForm(true)
              }
            } else {
              setShowNewTaskModal(false);
              setIsNewForm(true)
            }
          }}
          disabled={formDisabled}
          isNewForm={isNewForm}
        />
      )}
    </div>
  );
};

export default TasksView;
