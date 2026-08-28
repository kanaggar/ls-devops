import { Tooltip } from "antd";
import { InformationCircleIcon } from "@heroicons/react/24/outline";

interface contentDataType {
    formFieldName: string
    toolTipContent: string
}

const FormFieldWithTooltip = ({ formFieldName, toolTipContent }: contentDataType) => {
  return (
    <span>
      {formFieldName && <span>{formFieldName}</span>}
      <Tooltip 
        title={toolTipContent}
        className="w-5 ml-1 mb-1 h-5 cursor-pointer inline-block opacity-50">
          <InformationCircleIcon />
      </Tooltip>
    </span>
  );
};

export default FormFieldWithTooltip;
