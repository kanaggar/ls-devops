import { useEffect, useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { useApp } from "../hooks/provider";
import { Tag } from "antd";
import UserGuide from "./userGuide";
import { BookOpenIcon } from "@heroicons/react/24/outline";

export interface Links {
  name: string;
  href: string;
}

const Header = () => {
  const { user } = useApp();
  const initialLinks: Links[] = [
    { name: "Chat", href: "/" },
    { name: "Workflows", href: "/workflows" },
  ];

  const [links, setLinks] = useState<Links[]>(initialLinks);
  const [showUserGuide, setShowUserGuide] = useState(false);
  const navigate = useNavigate();

  useEffect(() => {
    let filteredLinks = initialLinks;

    if (!user?.workflows_enabled) {
      filteredLinks = filteredLinks.filter((link) => link.name !== "Workflows");
    }


    setLinks(filteredLinks);

    if (filteredLinks.length === 0) {
      navigate("redirect");
    }

    if (filteredLinks.length > 0) {
      navigate(filteredLinks[0].href);
    }
  }, [user]);

  return (
    <>
      <nav className="bg-primary text-primary mb-8 border-b border-secondary">
        <div className="  px-2 ">
          <div className="flex justify-between h-16">
            <div className="flex  lg:px-0 ">
              <div className="flex flex-shrink-0 pt-2">
                <a className="block  " href="/#">
                  <span className=" bg-primary  inline-block  absolute">
                    {" "}
                    <div className="inline-block text-accent   bg-primary">
                      <img
                        style={{ width: "48px", height: "48px" }}
                        src="/logo.png"
                        title="Logo"
                        alt="Logo"
                      />
                    </div>{" "}
                  </span>
                  <div className="ml-14 flex justify-center flex-col">
                    <span className="text-base">
                      {user?.client_app_config.primary_title === ""
                        ? "MAIA"
                        : user?.client_app_config.primary_title}
                    </span>
                    <span className="text-xs">
                      {user?.client_app_config.secondary_title === ""
                        ? "Multifunctional AI Assistant"
                        : user?.client_app_config.secondary_title}
                    </span>
                  </div>
                </a>
              </div>

              <div className="flex ml-6">
                {links.map((data, index) => {
                  return (
                    <div
                      key={index + "linkrow"}
                      className={`text-primary  items-center hover:text-accent  px-1 pt-1 block   text-sm font-medium `}
                    >
                      <NavLink
                        className="hover:text-accent h-full flex flex-col"
                        to={data.href}
                      >
                        {({ isActive }) => (
                          <>
                            <div className=" flex-1 flex-col flex">
                              <div className="flex-1"></div>
                              <div className="pb-2 px-3">{data.name}</div>
                            </div>
                            <div
                              className={`${isActive ? "bg-accent  " : "bg-secondary "
                                } w-full h-1 rounded-t-lg `}
                            ></div>
                          </>
                        )}
                      </NavLink>
                    </div>
                  );
                })}
              </div>
            </div>
            <div className="mt-auto mb-1 flex gap-5 items-center">
              <Tag color="default">Version: 2.2.5</Tag>
              <button
                className="bg-accent text-white rounded text-xs p-[5px]"
                onClick={() => setShowUserGuide(true)}
              >
                <BookOpenIcon className="w-4 h-4 inline-block mr-1" />
                User Guide
              </button>
            </div>
          </div>
        </div>
      </nav>
      <UserGuide
        open={showUserGuide}
        onCancel={() => {
          setShowUserGuide(false);
        }}
      />
    </>
  );
};

export default Header;
