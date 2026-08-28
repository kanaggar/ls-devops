import React from 'react';
import { Button, Modal, Table, message } from 'antd';
import type { TableProps } from "antd";
import { ArrowDownTrayIcon } from '@heroicons/react/24/outline';
import { getMaiaServerUrl, fetchJSON, getMimeType } from '../../../utils';
import { useCurrentSettings } from '../../../../hooks/ChatContextProvider';

interface FileListProps {
    open: boolean;
    onCancel: () => void;
}
interface FileListTableDataType {
    key: string;
    fileNameFull: string;
    group: string;
    index: string;
    fileType: string;
    contentType: string;
}
interface KnowledgeBaseDataType {
  id: number | null;
  index_name: string;
  index: string; //index_name => spaces removed and replaced with hyphen.
  group: string[]; 
  typ: string;
  default: boolean;
  grp_kb: (string | null)[];
}

interface selectedDptIdxDataType {
  index: string;
  group: string;
}

const serverUrl = getMaiaServerUrl();

const KBFileListModal = ({ open, onCancel }: FileListProps) =>  {
  const [loading, setLoading] = React.useState<boolean>(false);
  const [kbFilesListData, setFilesListData] = React.useState<FileListTableDataType[]>([]);
  const {selectedKnowledgeBase,currentKnowledgeBase} = useCurrentSettings() as any;

  const KBFileListURL = `${serverUrl}`;

  React.useEffect(() => {
    // Find the matching knowledge base object
    const selectedKB = currentKnowledgeBase.find((kb: KnowledgeBaseDataType) => kb.index === selectedKnowledgeBase);

    let selectedDptIdx;

    if (selectedKB) {
      selectedDptIdx = {
        index: selectedKB.index,
        group: selectedKB.group
      };
      fetchFilesList(selectedDptIdx);
    }

  },[]);

  const columns: TableProps<FileListTableDataType>["columns"] = [
    {
      title: "File Name",
      dataIndex: "fileNameFull",
      key: "fileNameFull",
    },
    {
      title: "Download",
      key: "action",
      width: "15%",
      align: "center",
      render: (_, record) => (
        <DownLoadIndFile record={record}></DownLoadIndFile>
      ),
    },
  ];

  const fetchFilesList = async (selectedDptIdx:selectedDptIdxDataType) => {
    setLoading(true);
    const url = `${KBFileListURL}/get_kb_files_list?group=${selectedDptIdx?.group}&idx=${selectedDptIdx?.index}`;
    const payLoad = {
      method: "GET",
      headers: {
        "Content-Type": "application/json",
      },
    };

    const onSuccess = (data: any) => {
      if (data) {
        const fileList = data.map((item:string, index:number) => {
            const parts = item.split('/');
            
            // Extract index, and file name
            const fileIndex = parts[3];
            const fileName = parts[4];
            
            //get the filetype, sometimes a file can have multiple '.'; so always target the last '.'
            const fileType = fileName.substring(fileName.lastIndexOf('.') + 1);

            return {
              key: `key_${index}`,
              fileNameFull: fileName,
              group: selectedDptIdx.group,
              index: fileIndex,
              fileType: fileType,
              contentType: getMimeType(fileType),
            };
        });

        setFilesListData(fileList);

      } else {
        message.error("Empty File list for the selected Knowledge base");
      }
      setLoading(false);
    };

    const onError = (err: any) => {
      message.error(err.message);
      setLoading(false);
    };

    fetchJSON(url, payLoad, onSuccess, onError);
  };

  return (
    <>
      <Modal
        title={<p>File List</p>}
        loading={loading}
        onCancel={onCancel}
        open={open}
        cancelText="Close"
        width={800}
        maskClosable={false}
        closable={false}
        okButtonProps={{ style: { display: 'none' } }}
      >
        <Table columns={columns} dataSource={kbFilesListData} pagination={false} scroll={{ y: 500 }} />
      </Modal>
    </>
  );
};


export default KBFileListModal;

//download file component
const DownLoadIndFile = ({ record }: any, ) => {
    const [isdownLoading, setIsDownLoading] = React.useState<boolean>(false);
    const downloadFileUrl = `${serverUrl}`; 

    React.useEffect(() => {
    },[]);

    const generateDownloadUrl = (record:any, e: React.MouseEvent<HTMLAnchorElement>) => {
        e.preventDefault(); 
        setIsDownLoading(true);
        const url = `${downloadFileUrl}/presigned-url`;
        const payLoad = {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            fileName: record.fileNameFull,
            category: "knowledge-base",
            group: record.group,
            knowledgeBaseName: record.index,
            scope: "download"
          }),
        };
    
        const onSuccess = (data: any) => {
          if (data) { 
            const link = document.createElement('a');
            link.href = data.presigned_url;
            link.setAttribute('download', record.fileNameFull);
            link.setAttribute('target', '_blank');
            document.body.appendChild(link);
            link.click();
            document.body.removeChild(link); 
            setIsDownLoading(false);
          } else {
            message.error("Empty File list for the selected Knowledge base");
            setIsDownLoading(false);
          }
        };
    
        const onError = (err: any) => {
          message.error(err.message);
          setIsDownLoading(false);
        };
    
        fetchJSON(url, payLoad, onSuccess, onError);
    };

    return (
        <>
              <a 
                href='#'
                onClick={(e)=> generateDownloadUrl(record,e)}
              >
              <Button 
                  type="text" 
                  danger 
                  loading = {isdownLoading} 
                  icon={<ArrowDownTrayIcon className="size-5"/>}
              >
              </Button>
            </a>
        </>
    )
};


