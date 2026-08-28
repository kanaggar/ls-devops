import { IModalTitle } from "../../types";
import { useApp } from "../../../hooks/provider";


const ModalTitle = ({
  title,
  isChatService
}: IModalTitle) => {

  const { workflowsDepartment, chatDepartment } = useApp();

  return (
    <div style={{ display: 'flex', alignItems: 'center' }}>
        <span> {title} </span>
        <span 
            style={{ 
            fontSize: '11px', 
            color: 'black', 
            backgroundColor: '#b3d9ff',
            padding: '2px 4px',  
            borderRadius: '4px',
            marginLeft: '10px'
          }} >Department: { isChatService? chatDepartment : workflowsDepartment }</span>
    </div>
  );
};

export default ModalTitle;
