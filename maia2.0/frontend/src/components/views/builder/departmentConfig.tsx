import { Tooltip, Select } from "antd";
import { useApp } from "../../../hooks/provider";
import { tooltipContent } from "../../utils";


const DepartmentConfig = () => {
  const { user, workflowsDepartment, setWorkflowsDepartment, allWorkflowsDepartment } = useApp();

  const onChange = (value: string) => {
    setWorkflowsDepartment(value);
  };

  return (
    <div className="mb-4 text-primary">
      {" "}
      <div className="flex justify-end">
        <span>
          {user && user.departments.length > 0 && (
            <>
              <Tooltip title={tooltipContent.selectDepartment}>
                <Select
                  placeholder="Department"
                  className="w-80 h-10"
                  defaultValue={workflowsDepartment}
                  onChange={onChange}
                >
                  {allWorkflowsDepartment?.map((value) => (
                    <Select.Option key={value} value={value}>
                      {value}
                    </Select.Option>
                  ))}
                </Select>
              </Tooltip>
            </>
          )}
        </span>
      </div>

    </div>
  );
};

export default DepartmentConfig;
