import React, { createContext, useContext, ReactNode, useCallback } from 'react';
import { Modal } from 'antd';
import { ExclamationCircleFilled } from '@ant-design/icons';

interface ConfirmContextProps {
  showConfirm: () => Promise<boolean>;
  resetModal: boolean;
  setResetModal: React.Dispatch<React.SetStateAction<boolean>>;
  currentInSessionFileType: string;
  setCurrentInSessionFileType: React.Dispatch<React.SetStateAction<string>>;
}

const ConfirmContext = createContext<ConfirmContextProps | undefined>(undefined);

interface ConfirmProviderProps {
  children: ReactNode;
}

export const ConfirmProvider: React.FC<ConfirmProviderProps> = ({ children }) => {
  const showConfirm = useCallback(() => {
    return new Promise<boolean>((resolve) => {
      Modal.warning({
        title: 'Not supported',
        icon: <ExclamationCircleFilled />,
        content: 'This operation is not supported by the model. Model will reset to the default one.',
        onOk() {
          resolve(true);
        }
      });
    });
  }, []);

  const [resetModal, setResetModal] = React.useState(false);
  const [currentInSessionFileType, setCurrentInSessionFileType] = React.useState<string>('');

  return (
    <ConfirmContext.Provider value={{ showConfirm, resetModal, setResetModal, currentInSessionFileType, setCurrentInSessionFileType }}>
      {children}
    </ConfirmContext.Provider>
  );
};

export const useConfirm = (): ConfirmContextProps => {
  const context = useContext(ConfirmContext);
  if (!context) {
    throw new Error('useConfirm must be used within a ConfirmProvider');
  }
  return context;
};
