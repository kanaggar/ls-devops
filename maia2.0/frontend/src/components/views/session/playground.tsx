import { Empty } from "antd";
import Sidebar from "./sidebar";
import { useApp } from "../../../hooks/provider";
import SessionView from "./session";
import DepartmentConfig from "../builder/departmentConfig";
import { useState } from "react";

const Playground = () => {
  const { currentSession } = useApp();

  const [sessionKey, setSessionKey] = useState(0);

  const onSessionChange = () => {
    setSessionKey(prevKey => prevKey + 1);
  };

  return (
    <div className="h-full">
      <div className="flex h-full">
        <div className="mr-2 rounded">
          <Sidebar onSessionClicked={onSessionChange} />
        </div>
        <div className="flex-1">
          <span className="flex justify-end">
            <DepartmentConfig />
          </span>
          {currentSession === null ? (
            <div className="w-full h-full flex items-center justify-center">
              <Empty
                image={Empty.PRESENTED_IMAGE_SIMPLE}
                description={<span>Create a new session to get started.</span>}
              />
            </div>
          ) : (
            <SessionView key={sessionKey} />
          )}
        </div>
      </div>
    </div>
  );
};

export default Playground;