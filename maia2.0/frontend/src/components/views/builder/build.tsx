import { Tabs } from "antd";
import {
  ChatBubbleLeftRightIcon,
  CpuChipIcon,
  Square3Stack3DIcon,
  UserGroupIcon,
  WrenchScrewdriverIcon,
} from "@heroicons/react/24/outline";
import AgentsView from "./agents";
import TasksView from "./tasks";
import WorkFlowsView from "./workflows";
import ToolsView from "./tools";
import Playground from "../session/playground";

const BuildView = () => {

  return (
    <div>
      <div className="mb-4 text-primary">
      {" "}
        <Tabs
          tabBarStyle={{ paddingLeft: 0, marginLeft: 0 }}
          defaultActiveKey="3"
          tabPosition="left"
          destroyInactiveTabPane={true}
          items={[
            {
              label: (
                <div className="w-full  ">
                  {" "}
                  <UserGroupIcon className="h-4 w-4 inline-block mr-1" />
                  Agents
                </div>
              ),
              key: "1",
              children: <AgentsView />,
            },
            {
              label: (
                <div className="w-full  ">
                  {" "}
                  <CpuChipIcon className="h-4 w-4 inline-block mr-1" />
                  Tasks
                </div>
              ),
              key: "2",
              children: <TasksView />,
            },
            {
              label: (
                <>
                  <Square3Stack3DIcon className="h-4 w-4 inline-block mr-1" />
                  Workflows
                </>
              ),
              key: "3",
              children: <WorkFlowsView />,
            },
            {
              label: (
                <>
                  <ChatBubbleLeftRightIcon className="h-4 w-4 inline-block mr-1" />
                  Sessions
                </>
              ),
              key: "4",
              children: <Playground />,
            },
            {
              label: (
                <>
                  <WrenchScrewdriverIcon className="h-4 w-4 inline-block mr-1" />
                  Tools
                </>
              ),
              key: "5",
              children: <ToolsView />,
            },
          ]}
        />
      </div>

      <div></div>
    </div>
  );
};

export default BuildView;
