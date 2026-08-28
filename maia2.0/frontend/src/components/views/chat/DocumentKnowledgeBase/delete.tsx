import { useEffect, useState, useRef } from "react";
import {
  Button,
  Col,
  Input,
  Modal,
  Row,
  Space,
  Table,
  Tag,
  message,
} from "antd";
import type { TableProps } from "antd";
import { ExclamationCircleFilled } from "@ant-design/icons";
import { MagnifyingGlassIcon, TrashIcon } from "@heroicons/react/24/outline";
import {
  ScopeType,
  useCurrentSettings,
} from "../../../../hooks/ChatContextProvider";
import { fetchJSON, getMaiaServerUrl } from "../../../utils";
import { useApp } from "../../../../hooks/provider";

export interface KnowledgeBase {
  name: string;
  department: string;
  chunkSize: number;
  chunkOverlap: number;
}

interface DeleteProps {
  open: boolean;
  onCancel: () => void;
}

interface DataType {
  key: string;
  name: string;
  indexName: string;
  department: string;
}

const DeleteKnowledgeBaseModal = ({ open, onCancel }: DeleteProps) => {
  const { user, chatDepartment } = useApp();
  const { confirm } = Modal;

  const serverUrl = getMaiaServerUrl();
  const knowledgeBaseUrl = `${serverUrl}/knowledge-base`;

  const {
    currentKnowledgeBase,
    setCurrentKnowledgeBase,
    setSelectedKnowledgeBase,
    selectedKnowledgeBase,
    setCurrentScope,
  } = useCurrentSettings();

  const [kbData, setKBData] = useState<DataType[]>([]);
  const [filteredData, setFilteredData] = useState<DataType[]>([]);
  const [searchTerm, setSearchTerm] = useState("");
  const debounceTimeoutRef = useRef<number | null>(null);

  useEffect(() => {
    if (currentKnowledgeBase instanceof Array) {
      const data = currentKnowledgeBase.filter((item) => item.group === user?.departments.find( dept => dept.dpt === chatDepartment)?.grp).map((item: any, index: number) => ({
        key: index.toString(),
        name: item.index_name,
        indexName: item.index,
        department: chatDepartment,
      }));
      setKBData(data);
    }
  }, [currentKnowledgeBase]);

  useEffect(() => {
    if (debounceTimeoutRef.current) {
      clearTimeout(debounceTimeoutRef.current);
    }

    debounceTimeoutRef.current = window.setTimeout(() => {
      if (searchTerm) {
        const data = kbData.filter((item) =>
          item.name.toLowerCase().includes(searchTerm.toLowerCase())
        );
        setFilteredData(data);
      } else {
        setFilteredData(kbData);
      }
    }, 300);

    return () => {
      if (debounceTimeoutRef.current) {
        clearTimeout(debounceTimeoutRef.current);
      }
    };
  }, [kbData, searchTerm]);

  const deleteAPI = async (item: DataType) => {
    const payLoad = {
      method: "DELETE",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        category: "knowledge-base",
        idxName: item.name,
        group: user?.departments.find( dept => dept.dpt === item.department)?.grp,
        userId: user?.user_info.id,
      }),
    };

    const onSuccess = async (data: any) => {
      console.log(data);
    };

    const onError = (err: any) => {
      message.error(err.message);
      throw new Error(err.message || 'Failed to delete item');
    };

    await fetchJSON(knowledgeBaseUrl, payLoad, onSuccess, onError);
  };

  const showConfirm = (item: DataType) => {
    confirm({
      title: "Are you sure you want to delete?",
      icon: <ExclamationCircleFilled />,
      content:
        "Once you confirm, the knowledge base will be deleted from both storage and index.",
      okText: "Delete",
      async onOk() {
        const cancelButton = document.querySelector(
          ".ant-modal-confirm-btns .ant-btn.ant-btn-default"
        );
        if (cancelButton) {
          cancelButton.setAttribute("disabled", "true");
        }
        try {
          await deleteAPI(item);
          setCurrentKnowledgeBase((prevState: any) =>
            prevState.filter(
              (kbItem: any) => kbItem.index !== item.indexName
            )
          );
          setKBData((prevData) =>
            prevData.filter((kbItem) => kbItem.indexName !== item.indexName)
          );

          if (item.indexName === selectedKnowledgeBase) {
            setSelectedKnowledgeBase("");
            setCurrentScope(ScopeType.LLMChat);
          }

          if (cancelButton) {
            cancelButton.removeAttribute("disabled");
          }
          return Promise.resolve();
        } catch (error) {
          if (cancelButton) {
            cancelButton.removeAttribute("disabled");
          }
          return Promise.reject();
        }
      },
      onCancel() {},
    });
  };

  const columns: TableProps<DataType>["columns"] = [
    {
      title: "Name",
      dataIndex: "name",
      key: "name",
    },
    {
      title: "Index Name",
      dataIndex: "indexName",
      key: "indexName",
    },
    {
      title: "Department",
      dataIndex: "department",
      key: "department",
      width: "20%",
      align: "center",
      render: (text) => <Tag color="green">{text.toUpperCase()}</Tag>,
    },
    {
      title: "Action",
      key: "action",
      width: "15%",
      align: "center",
      render: (_, record) => (
        <Space size="middle">
          <Button type="link" danger onClick={() => showConfirm(record)}>
            <TrashIcon className="w-5 h-5" />
          </Button>
        </Space>
      ),
    },
  ];

  const handleSearchChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const value = e.target.value;
    setSearchTerm(value);
  };

  return (
    <>
      <Modal
        title="Delete Knowledge Base"
        okButtonProps={{ style: { display: "none" } }}
        onCancel={onCancel}
        open={open}
        cancelText="Close"
        width={1024}
        maskClosable={false}
        closable={false}
      >
        <Row gutter={[16, 16]}>
          <Col xs={24} sm={24} lg={24}>
            <Input
              size="large"
              placeholder="Search knowledge name"
              onChange={handleSearchChange}
              allowClear
              prefix={<MagnifyingGlassIcon className="size-5" />}
            />
          </Col>

          <Col xs={24} sm={24} lg={24}>
            <Table
              columns={columns}
              dataSource={filteredData}
              pagination={false}
              scroll={{ y: 800 }}
            />
          </Col>
        </Row>
      </Modal>
    </>
  );
};

export default DeleteKnowledgeBaseModal;