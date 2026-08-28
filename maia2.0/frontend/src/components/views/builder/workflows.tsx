import React, { useEffect, useState } from "react";
import { Spin, message } from "antd";
import { InformationCircleIcon, PlusIcon } from "@heroicons/react/24/outline";
import { Card, LaunchButton } from "../../atoms";
import { fetchJSON, getServerUrl, timeAgo, truncateText } from "../../utils";
import { useApp } from "../../../hooks/provider";
import { IWorkflowConfig, IWorkflowCreation } from "../../types";
import WorkFlowConfig from "./workFlowConfig";
import DepartmentConfig from "./departmentConfig";

const WorkFlowsView = () => {
  const [formDisabled, setFormDisabled] = React.useState(false);

  const {
    user,
    workFlows,
    setWorkFlows,
    updateWorkFlowData,
    workflowsDepartment,
    setCurrentSession
  } = useApp();
  const serverUrl = getServerUrl();
  const listWorkFlowUrl = `${serverUrl}/workflows`;
  const workFlowUrl = `${serverUrl}/workflow`;

  const [selectedWorkFlow, setSelectedWorkFlow] =
    React.useState<IWorkflowConfig | null>(null);

  const [showNewWorkFlowModal, setShowNewWorkFlowModal] = useState(false);
  const [isNewForm, setIsNewForm] = useState(true)
  const [isLoading, setIsLoading] = useState(false);

  const fetchWorkFlow = () => {
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        const availableWorkFlows = data.data.filter(
          (item: IWorkflowConfig) => !item.isDeleted
        );
        setWorkFlows(availableWorkFlows);
        setIsLoading(false);
      } else {
        message.error(data.message);
      }
    };
    const onError = (err: any) => {
      message.error(err.message);
      setIsLoading(false);
    };

    fetchJSON(
      listWorkFlowUrl,
      payLoad,
      onSuccess,
      onError,
      true,
      workflowsDepartment,
      user
    );
  };

  const saveWorkFlow = (workFlow: IWorkflowCreation) => {
    workFlow.tasks = (workFlow?.tasks || []).map((task: string) =>
      JSON.parse(task)
    );

    const payLoad = {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        userEmail: user?.user_info.id,
        ...workFlow,
        group: user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.grp,
        createdBy: user?.user_info.name,
      }),
    };

    const onSuccess = (data: any) => {
      if (data && data.message) {
        getWorkFlow(data.data, data.message);
      } else {
        message.error(data.message);
      }
    };
    const onError = (err: any) => {
      setFormDisabled(false);
      message.error(err.message);
    };
    fetchJSON(workFlowUrl, payLoad, onSuccess, onError);
  };

  const getWorkFlow = (workFlowID: string, messageValue: string) => {
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        message.success(messageValue);
        updateWorkFlowData(data.data);
      } else {
        message.error(data.message);
      }
      setShowNewWorkFlowModal(false);
      setFormDisabled(false);
    };
    const onError = (err: any) => {
      message.error(err.message);
    };
    fetchJSON(
      `${workFlowUrl}/${workFlowID}`,
      payLoad,
      onSuccess,
      onError,
      true,
      workflowsDepartment,
      user
    );
  };

  const updateWorkFlow = (workFlow: IWorkflowCreation) => {
    workFlow.tasks = (workFlow.tasks || []).map((task: string) =>
      JSON.parse(task)
    );

    const payLoad = {
      method: "PUT",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        ...workFlow,
        group: selectedWorkFlow?.pk,
        updatedBy: user?.user_info.name,
        department: selectedWorkFlow?.pk
      }),
    };

    const url = `${workFlowUrl}/${selectedWorkFlow?.sk}`;

    const onSuccess = (data: any) => {
      if (data && data.message) {
        getWorkFlow(data.data, data.message);
      } else {
        message.error(data.message);
      }
      setShowNewWorkFlowModal(false);
      setFormDisabled(false);
    };
    const onError = (err: any) => {
      setFormDisabled(false);
      message.error(err.message);
    };
    fetchJSON(url, payLoad, onSuccess, onError);
  };

  const workFlowRows = (workFlows || []).filter(item => item.pk === user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.grp).map(
    (workFlow: IWorkflowConfig, i: number) => {
      return (
        <div key={"workFlowRow" + i} style={{ width: "200px" }}>
          <Card
            className="h-full p-2 cursor-pointer"
            title={truncateText(workFlow.name, 25)}
            onClick={() => {
              setSelectedWorkFlow(workFlow);
              setShowNewWorkFlowModal(true);
              setIsNewForm(false)
            }}
          >
            <div style={{ minHeight: "65px" }} className="my-2 break-words">
              {/* {truncateText(workFlow.name || "", 65)} */}
            </div>
            <div
              onMouseEnter={(e) => {
                e.stopPropagation();
              }}
              className="mt-2 flex items-center justify-between "
            >
              {/* <div className="text-xs">{timeAgo(workFlow.updatedAt || "")}</div> */}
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
    }
  );


  return (
    <div className="text-primary">
      <div className="mb-2 relative">
        <div className="flex mt-2 pb-2 mb-2 border-b">
          <div className="flex-1 font-semibold mb-2 ">
            {" "}
            Workflows ({workFlowRows.length}){" "}
          </div>
          <span className="mr-2">
            <DepartmentConfig />
          </span>
          {user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.isAdmin && (
            <LaunchButton
              className="text-sm p-2 px-3  w-36 h-10"
              onClick={() => {
                setSelectedWorkFlow(null);
                setShowNewWorkFlowModal(true);
                setFormDisabled(false);
                setIsNewForm(true)
              }}
            >
              {" "}
              <PlusIcon className="w-5 h-5 inline-block mr-1" />
              New Workflow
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

      {workFlows && workFlows.length === 0 && !isLoading && (
        <div className="text-sm border mt-4 rounded text-secondary p-2">
          <InformationCircleIcon className="h-4 w-4 inline mr-1" />
          No workflows found. Please create a new workflow.
        </div>
      )}

      {workFlows && workFlows.length > 0 && !isLoading && (
        <div className="w-full  relative">
          <div className="flex flex-wrap gap-3">{workFlowRows}</div>
        </div>
      )}

      {showNewWorkFlowModal && (
        <WorkFlowConfig
          open={showNewWorkFlowModal}
          config={selectedWorkFlow || null}
          onCancel={() => {
            setSelectedWorkFlow(null);
            setShowNewWorkFlowModal(false);
            setFormDisabled(false);
            setIsNewForm(true)
          }}
          onConfirm={(data: IWorkflowConfig, isTouched) => {
            if (isTouched) {
              setFormDisabled(true);
              if (selectedWorkFlow?.sk && user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.isAdmin) {
                updateWorkFlow(data as unknown as IWorkflowCreation);
                setIsNewForm(true)
              } else {
                saveWorkFlow(data as unknown as IWorkflowCreation);
                setIsNewForm(true)
              }
            } else {
              setShowNewWorkFlowModal(false);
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

export default WorkFlowsView;