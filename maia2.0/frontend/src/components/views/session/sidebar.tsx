import React, { useState } from "react";
import { Flex, Input, Skeleton, message } from "antd";
import {
  MagnifyingGlassIcon,
  PlusIcon,
  Square3Stack3DIcon,
  UserIcon,
} from "@heroicons/react/24/outline";
import { LaunchButton } from "../../atoms";
import SessionConfig from "./sessionConfig";
import { useApp } from "../../../hooks/provider";
import { ISessionConfig } from "../../types";
import { fetchJSON, getServerUrl, timeAgo, truncateText } from "../../utils";

const Sidebar = ({ onSessionClicked }: { onSessionClicked: () => void }) => {
  const [formDisabled, setFormDisabled] = React.useState(false);
  const {
    sessions,
    setSessions,
    updateSessionData,
    updateCurrentSessionData,
    setCurrentSession,
    user,
    workFlows,
    workflowsDepartment,
    currentSession,
  } = useApp();
  const serverUrl = getServerUrl();
  const listSessionsUrl = `${serverUrl}/sessions`;
  const sessionUrl = `${serverUrl}/session`;

  const [showNewSessionModal, setShowNewSessionModal] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [searchText, setSearchText] = useState('');

  const fetchSessions = () => {
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        const availableSessions = data.data.filter(
          (item: ISessionConfig) => !item.isDeleted
        );
        setSessions(availableSessions);
        setIsLoading(false);
        setCurrentSession(null);
      } else {
        message.error(data.message);
      }
    };
    const onError = (err: any) => {
      message.error(err.message);
      setIsLoading(false);
    };
    fetchJSON(
      listSessionsUrl,
      payLoad,
      onSuccess,
      onError,
      true,
      workflowsDepartment,
      user
    );
  };

  const saveSession = (session: any) => {
    session.workflowName = workFlows?.find(
      (workflow) => workflow?.sk == session?.workflowId
    )?.name;

    const payLoad = {
      method: "POST",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        userEmail: user?.user_info.email,
        userId: user?.user_info.id,
        ...session,
        group: user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.grp,
        createdBy: user?.user_info.name,
        department: user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.dpt,
      }),
    };

    const onSuccess = (data: any) => {
      if (data && data.message) {
        getSession(data.data, data.message);
      } else {
        message.error(data.message);
      }
    };
    const onError = (err: any) => {
      message.error(err.message);
    };
    fetchJSON(sessionUrl, payLoad, onSuccess, onError);
  };

  const getSession = (sessionID: string, messageValue: string) => {
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        message.success(messageValue);
        updateSessionData(data.data);
        updateCurrentSessionData(data.data);
      } else {
        message.error(data.message);
      }
      setShowNewSessionModal(false);
      setFormDisabled(false);
    };
    const onError = (err: any) => {
      message.error(err.message);
    };
    fetchJSON(
      `${sessionUrl}/${sessionID}`,
      payLoad,
      onSuccess,
      onError,
      true,
      workflowsDepartment,
      user
    );
  };

  const sessionRows = (sessions || [])
    .filter(
      (item) => item.pk === user?.departments.filter( (item) => item.dpt === workflowsDepartment)[0]?.grp
    )
    .filter((session) => {
      const searchLower = searchText.toLowerCase();
      return (
        session.name.toLowerCase().includes(searchLower) ||
        session.workflow?.name.toLowerCase().includes(searchLower) ||
        (session.createdBy && session.createdBy.toLowerCase().includes(searchLower))
      );
    })
    .map((session: ISessionConfig, index: number) => {
      return (
        <div
          key={session.sk}
          className="group relative  mb-2 pb-1  border-b border-dashed "
        >
          <div
            className={`rounded p-2 cursor-pointer bg-secondary text-primary flex flex-col gap-3   ${
              session.sk === currentSession?.sk
                ? "border-accent border-l-4"
                : ""
            }`}
            role="button"
            onClick={() => {
              if (session.sk !== currentSession?.sk) {
                setCurrentSession(session);
                onSessionClicked();
              }
            }}
          >
            <div
              className={`font-medium ${
                session.sk === currentSession?.sk ? "text-accent" : ""
              }`}
            >
              {truncateText(session?.name, 20)}
            </div>
            <div className="text-xs mt-1">
              <Square3Stack3DIcon className="h-4 w-4 inline-block mr-1" />
              {session?.workflow?.name}
            </div>
            <Flex className="text-xs" justify="space-between">
              <span>
                <UserIcon className="h-4 w-4 inline-block" />{" "}
                {session.createdBy}{" "}
              </span>
              <span>{timeAgo(session.createdAt || "")} </span>
            </Flex>
          </div>
        </div>
      );
    });

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setSearchText(e.target.value);
  };

  return (
    <div
      style={{
        minWidth: "350px",
        maxWidth: "350px",
      }}
      className="h-full"
    >
      <div className="flex flex-col h-full py-2 pr-2 border-r">
        <div className="mb-2 relative">
          <div className="font-semibold pb-1 border-b flex items-center justify-between">
            <div>Sessions </div>

            <LaunchButton
              className="text-sm p-2 px-3"
              onClick={() => {
                setShowNewSessionModal(true);
              }}
            >
              {" "}
              <PlusIcon className="w-5 h-5 inline-block mr-1" />
              New
            </LaunchButton>
          </div>
        </div>
        <Input
              
                placeholder="Search"
                onChange={handleSearchChange}
                allowClear
                className="mb-2"
                prefix={<MagnifyingGlassIcon className="size-5" />}
              />
        <div
          className="overflow-hidden flex flex-col h-full overflow-y-scroll scroll rounded"
          style={{ height: "calc(100vh - 160px)" }}
        >
          {isLoading && (
            <div
              style={{
                minWidth: "350px",
                maxWidth: "350px",
              }}
              className="h-full"
            >
              <div className="flex flex-col h-full py-2 pr-2 border-r">
                <Skeleton active />
              </div>
            </div>
          )}
          {sessions && sessions.length > 0 && !isLoading && (
            <>
              {sessionRows}
            </>
          )}
          {sessions && sessions.length === 0 && (
            <p className="text-xs text-gray-500">
              No sessions found. Create a new session to get started.
            </p>
          )}
        </div>
      </div>

      {showNewSessionModal && (
        <SessionConfig
          open={showNewSessionModal}
          onCancel={() => {
            setShowNewSessionModal(false);
          }}
          onConfirm={(data: ISessionConfig, isTouched) => {
            if (isTouched) {
              setFormDisabled(true);
              saveSession(data);
            }
          }}
          disabled={formDisabled}
        />
      )}
    </div>
  );
};

export default Sidebar;