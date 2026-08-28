import React, { useEffect } from "react";
import { useState } from "react";
import { Table, TableProps } from "antd";
import { useApp } from "../../../hooks/provider";

interface DataType {
  key: string;
  name: string;
  description: string;
}

const columns: TableProps<DataType>["columns"] = [
  {
    title: "Tool Name",
    dataIndex: "toolName",
    key: "toolName",
  },
  {
    title: "Description",
    dataIndex: "description",
    key: "description",
  },
];

const ToolsView = () => {
  const { tools } = useApp();

  const [toolData, setToolData] = useState<any[]>();

  useEffect(() => {
    if (tools) {
      const data = tools.map((tool) => {
        return {
          key: tool.sk,
          toolName: tool.name,
          description: tool.description,
        };
      });

      setToolData(data);
    }
  }, [tools]);

  return <Table columns={columns} dataSource={toolData} pagination={false} />;
};

export default ToolsView;
