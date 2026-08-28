import { useState } from "react";
import { ChevronRightIcon, ChevronLeftIcon } from "@heroicons/react/24/outline";
import { Button } from "antd";
import AdminPanel from "./adminPanel";
import AdvanceSettings from "./advanceSettings";
import { useApp } from "../../../hooks/provider";

const SettingsPanel = () => {
  const [expanded, setExpanded] = useState(false);
  const { user } = useApp();
  const togglePanel = () => {
    setExpanded(!expanded);
  };
  return (
    <div
      style={{
        minWidth: "50px",
        maxWidth: "300px",
        transition: "width 0.3s ease-in-out",
        width: expanded ? "300px" : "0",
      }}
      className="h-full"
    >
      <div className="flex flex-col h-full p-2 border-r">
        <div className="ml-auto">
          <Button
            className="flex items-center justify-center"
            icon={
              expanded ? (
                <ChevronLeftIcon className="w-5 h-5" />
              ) : (
                <ChevronRightIcon className="w-5 h-5" />
              )
            }
            onClick={togglePanel}
          />
        </div>
        <div
          className="overflow-hidden overflow-y-scroll scroll transition-all duration-500 ease-in-out"
          style={{
            maxHeight: expanded ? "calc(100vh - 140px)" : "0",
            opacity: expanded ? 1 : 0,
            padding: expanded ? "0 10px" : "0",
          }}
        >
          <AdminPanel />
          <AdvanceSettings />
        </div>
      </div>
    </div>
  );
};

export default SettingsPanel;
