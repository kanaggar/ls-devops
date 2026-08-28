import { Outlet } from "react-router-dom";
import Header from "./header";
import { useApp } from "../hooks/provider";
import { Spin } from "antd";

const Layout = () => {
  const { appLoading } = useApp();

  return (
      <div className="h-full flex flex-col">
        <Header />
        <main
          className="flex-1  text-primary "
          style={{ height: "calc(100% - 97px)" }}
        >
          <Outlet />
        </main>
        <Spin tip="Loading" spinning={appLoading} size="small" fullscreen >
        </Spin>
      </div>
  );
};
export default Layout;
