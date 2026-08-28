import React, { useEffect, useState } from "react";
import { Spin, message } from "antd";
import { InformationCircleIcon, PlusIcon } from "@heroicons/react/24/outline";
import { Card, LaunchButton } from "../../atoms";
import { fetchJSON, getServerUrl, timeAgo, truncateText } from "../../utils";
import { useApp } from "../../../hooks/provider";
import { IAgentConfig } from "../../types";
import AgentsConfig from "./agentConfig";
import DepartmentConfig from "./departmentConfig";
type ModelConfig = {
  used_by: string[];
  model_name?: string;
  [key: string]: any;
};

const AgentsView = () => {
  const [formDisabled, setFormDisabled] = React.useState(false);

  const { user, agents, setAgents, updateAgentData, workflowsDepartment, setCurrentSession } = useApp();
  const serverUrl = getServerUrl();
  const listAgentsUrl = `${serverUrl}/agents`;
  const agentsUrl = `${serverUrl}/agent`;
  const appName = "workflows"

  const [selectedAgent, setSelectedAgent] = React.useState<IAgentConfig | null>(
    null
  );

  const [showNewAgentModal, setShowNewAgentModal] = useState(false);
  const [isNewForm, setIsNewForm] = useState(true)
  const [isLoading, setIsLoading] = useState(false);
  const { modelConfigs } = useApp();
  const [modelNames, setModelNames] = useState<string[]>([]);

  const fetchAgents = () => {
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        const availableAgents = data.data.filter(
          (item: IAgentConfig) => !item.isDeleted
        );
        setAgents(availableAgents);
        setIsLoading(false);
      } else {
        message.error(data.message);
      }
    };
    const onError = (err: any) => {
      message.error(err.message);
      setIsLoading(false);
    };


    fetchJSON(listAgentsUrl, payLoad, onSuccess, onError, true, workflowsDepartment, user);
  };

  const saveAgent = (agent: IAgentConfig) => {
    const payLoad = {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        userEmail: user?.user_info.id,
        ...agent,
        group: user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.grp,
        createdBy: user?.user_info.name,
      }),
    };

    const onSuccess = (data: any) => {
      if (data && data.message) {
        getAgent(data.data, data.message);
      } else {
        message.error(data.message);
      }
    };
    const onError = (err: any) => {
      setFormDisabled(false);
      message.error(err.message);
    };
    fetchJSON(agentsUrl, payLoad, onSuccess, onError);
  };

  const getAgent = (agentID: string, messageValue: string) => {
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        message.success(messageValue);
        updateAgentData(data.data);
      } else {
        message.error(data.message);
      }
      setShowNewAgentModal(false);
      setFormDisabled(false);
    };
    const onError = (err: any) => {
      message.error(err.message);
    };

    fetchJSON(`${agentsUrl}/${agentID}`, payLoad, onSuccess, onError, true, workflowsDepartment, user);
  };

  const updateAgent = (agent: IAgentConfig) => {
    const payLoad = {
      method: "PUT",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        ...agent,
        group: selectedAgent?.pk,
        updatedBy: user?.user_info.name,
      }),
    };

    const url = `${agentsUrl}/${selectedAgent?.sk}`;

    const onSuccess = (data: any) => {
      if (data && data.message) {
        getAgent(data.data, data.message);
      } else {
        message.error(data.message);
      }
    };
    const onError = (err: any) => {
      setFormDisabled(false);
      message.error(err.message);
    };
    fetchJSON(url, payLoad, onSuccess, onError);

  };

  useEffect(() => {
    const models = modelConfigs
      .filter((config: { [key: string]: ModelConfig }) => {
        const modelConfig = Object.values(config)[0];
        return modelConfig.used_by && modelConfig.used_by.includes(appName);
      })
      .map((config: { [key: string]: ModelConfig }) => {
        const modelConfig = Object.values(config)[0];
        return modelConfig.model_name || Object.keys(config)[0];
      })
      .sort();

    setModelNames(models);
  }, [modelConfigs]);

  const agentRows = (agents || []).filter(agent => agent.pk === user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.grp).map((agent: IAgentConfig, i: number) => {
    return (
      <div key={"agentRow" + i} style={{ width: "200px" }}>
        <Card
          className="h-full p-2 cursor-pointer"
          title={truncateText(agent.name, 25)}
          onClick={() => {
            setSelectedAgent(agent);
            setShowNewAgentModal(true);
            setIsNewForm(false)
          }}
        >
          <div style={{ minHeight: "65px" }} className="my-2 break-words">
            {truncateText(agent.backstory || "", 65)}
          </div>
          <div
            onMouseEnter={(e) => {
              e.stopPropagation();
            }}
            className="mt-2 flex items-center justify-between "
          >
            {/* <div className="text-xs">{timeAgo(agent.updatedAt || "")}</div> */}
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

  useEffect(() => {
  }, [workflowsDepartment])

  return (
    <div className="text-primary">
      <div className="mb-2 relative">
        <div className="flex mt-2 pb-2 mb-2 border-b">
          <div className="flex-1 font-semibold mb-2 ">
            {" "}
            Agents ({agentRows.length}){" "}
          </div>
          <span className="mr-2">
            <DepartmentConfig />
          </span>
          {user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.isAdmin && (
            <LaunchButton
              className="text-sm p-2 px-3 w-36 h-10"
              onClick={() => {
                setSelectedAgent(null);
                setShowNewAgentModal(true);
                setFormDisabled(false);
                setIsNewForm(true);
              }}
            >
              {" "}
              <PlusIcon className="w-5 h-5 inline-block mr-1" />
              New Agent
            </LaunchButton>)
          }
        </div>
      </div>

      {isLoading && (<div className="h-full flex items-center justify-center">
        <Spin tip="Loading" size="large">
          <div className="content" />
        </Spin>
      </div>)}

      {agents && agents.length === 0 && !isLoading && (
        <div className="text-sm border mt-4 rounded text-secondary p-2">
          <InformationCircleIcon className="h-4 w-4 inline mr-1" />
          No agents found. Please create a new agent.
        </div>
      )}

      {agents && agents.length > 0 && !isLoading && (
        <div className="w-full  relative">
          <div className="flex flex-wrap gap-3">{agentRows}</div>
        </div>
      )}

      {showNewAgentModal && (
        <AgentsConfig
          open={showNewAgentModal}
          config={selectedAgent || null}
          onCancel={() => {
            setSelectedAgent(null);
            setShowNewAgentModal(false);
            setFormDisabled(false);
            setIsNewForm(true);
          }}
          onConfirm={(data: IAgentConfig, isTouched) => {
            if (isTouched) {
              setFormDisabled(true);
              if (selectedAgent?.sk && user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.isAdmin) {
                updateAgent(data);
                setIsNewForm(true)
              } else {
                saveAgent(data);
                setIsNewForm(true)
              }
            } else {
              setShowNewAgentModal(false);
              setIsNewForm(true)
            }
          }}
          disabled={formDisabled}
          llms={modelNames}
          isNewForm={isNewForm}
        />
      )}
    </div>
  );
};

export default AgentsView;
