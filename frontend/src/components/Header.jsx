import React, { useEffect, useState } from "react";
import {
  Shield,
  LogOut,
  User2,
  Bell,
  MapPin,
  ChevronDown,
} from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import { useNavigate } from "react-router-dom";
import { formatDate } from "../utils/datetime";

const Header = ({
  activeTab = "home",
  setActiveTab,
  unreadCount = 0,
  onOpenNotifications,
}) => {
  const navigate = useNavigate();

  const [time, setTime] = useState("");
  const [showProfileMenu, setShowProfileMenu] =
    useState(false);

  const [currentUser, setCurrentUser] =
    useState(null);

  //load current user
  useEffect(() => {
    const loadUser = () => {
      try {
        const storedUser =
          localStorage.getItem(
            "wildguard_user"
          );

        if (storedUser) {
          setCurrentUser(
            JSON.parse(storedUser)
          );
        } else {
          setCurrentUser(null);
        }
      } catch (error) {
        console.error(
          "Unable to load user:",
          error
        );

        setCurrentUser(null);
      }
    };

    loadUser();

    /*
     * Allows Header to update if another component
     * changes the authentication state.
     */

    window.addEventListener(
      "storage",
      loadUser
    );

    return () => {
      window.removeEventListener(
        "storage",
        loadUser
      );
    };
  }, []);

 // SYSTEM LOCAL TIME
useEffect(() => {
  const updateTime = () => {
    const now = new Date();
    setTime(
      `${formatDate(now)} ${now.toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false,
      })}`
    );
  };
  // Display immediately
  updateTime();
  // Update every second
  const interval = setInterval(updateTime, 1000);
  return () => clearInterval(interval);
}, []);

  //role

  const getRoleName = () => {
    if (!currentUser) return "Guest";

    switch (currentUser.role) {
      case "admin":
        return "Administrator";

      case "operator":
        return "Forest Operator";

      case "landowner":
        return "Landowner";

      case "village_head":
        return "Village Head";

      default:
        return "User";
    }
  };

  const getRoleColor = () => {
    if (!currentUser) {
      return "text-slate-600";
    }

    switch (currentUser.role) {
      case "admin":
        return "text-purple-600";

      case "operator":
        return "text-emerald-600";

      case "landowner":
        return "text-amber-600";

      case "village_head":
        return "text-blue-600";

      default:
        return "text-emerald-600";
    }
  };

  // role based navigation

  const getTabs = () => {
    if (!currentUser) {
      return [
        {
          id: "home",
          label: "Overview",
        },
      ];
    }

    //landowner

    if (
      currentUser.role ===
      "landowner"
    ) {
      return [
        {
          id: "home",
          label: "Overview",
        },
        {
          id: "stakeholder",
          label: "My land",
        },
        {
          id: "sms",
          label: "SMS Alerts",
        },
        {
          id: "dashboard",
          label: "Live Monitor",
        },
      ];
    }

    //village head

    if (
      currentUser.role ===
      "village_head"
    ) {
      return [
        {
          id: "home",
          label: "Overview",
        },
        {
          id: "stakeholder",
          label: "My village",
        },
        {
          id: "sms",
          label: "SMS Alerts",
        },
        {
          id: "dashboard",
          label: "Live Monitor",
        },
      ];
    }

    //field operator

    if (
      currentUser.role ===
      "operator"
    ) {
      return [
        {
          id: "home",
          label: "Overview",
        },
        {
          id: "dashboard",
          label: "Live Monitor",
        },
        {
          id: "sms",
          label: "SMS Center",
        },
        {
          id: "admin",
          label: "Control Panel",
        },
      ];
    }

    //admin

    if (
      currentUser.role ===
      "admin"
    ) {
      return [
        {
          id: "home",
          label: "Overview",
        },
        {
          id: "dashboard",
          label: "Live Monitor",
        },
        {
          id: "sms",
          label: "SMS Center",
        },
        {
          id: "admin",
          label: "Control Panel",
        },
      ];
    }

    return [];
  };

  const tabs = getTabs();

  // navigation tabs

  const handleTabChange = (tabId) => {
    setShowProfileMenu(false);

    if (setActiveTab) {
      setActiveTab(tabId);
    }

    /*
     * If your application uses separate routes,
     * these routes will work automatically.
     */

    const routes = {
      home: "/home",
      dashboard: "/home?tab=dashboard",
      sms: "/home?tab=sms",
      stakeholder:
        "/home?tab=stakeholder",
      admin: "/home?tab=admin",
    };

    if (routes[tabId]) {
      navigate(routes[tabId]);
    }
  };

  //logout

  const handleLogout = () => {
    setShowProfileMenu(false);

    localStorage.removeItem(
      "wildguard_user"
    );

    localStorage.removeItem(
      "wildguard_token"
    );

    setCurrentUser(null);

    navigate("/login", {
      replace: true,
    });
  };

  // user initialization 

  const userInitial =
    currentUser?.username
      ?.charAt(0)
      ?.toUpperCase() || "U";

  return (
    <header
      id="main_header"
      className="sticky top-0 z-40 border-b border-slate-200 bg-white/90 px-3 py-2.5 backdrop-blur-md sm:px-4 md:px-6"
    >

      <div className="mx-auto flex max-w-350 flex-col gap-3">

        {/* TOP HEADER */}

        <div className="flex items-center justify-between gap-3">

          {/* LOGO */}

          <button
            type="button"
            onClick={() =>
              handleTabChange("home")
            }
            className="flex cursor-pointer items-center gap-2 border-0 bg-transparent text-left"
          >

            <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/10 p-1.5 text-emerald-600 shadow-md shadow-emerald-950/20">

              <Shield
                className="h-6 w-6"
                id="logo_icon"
              />

            </div>

            <div>

              <h1 className="flex items-center gap-1.5 text-base font-semibold tracking-tight text-slate-900 sm:text-lg">

                WildGuard

                <span className="text-emerald-600">
                  AI
                </span>

              </h1>

              <span className="hidden text-xs text-slate-600 sm:block">
                Wildlife monitoring for protected areas
              </span>

            </div>

          </button>

          {/* RIGHT SIDE */}

          <div className="flex items-center gap-2">

            {/* SYSTEM STATUS */}

            <div className="hidden items-center gap-2 px-1 lg:flex">

              <span className="size-1.5 rounded-full bg-emerald-400" />

              <span className="text-sm text-slate-600">
                Connected
              </span>

            </div>

            {/* MOBILE NOTIFICATION */}

            {currentUser && (
              <button
                type="button"
                onClick={
                  onOpenNotifications
                }
                className="relative grid size-9 cursor-pointer place-items-center rounded-lg border border-slate-200 bg-slate-50 text-slate-600 transition hover:bg-slate-100 hover:text-slate-900 md:hidden"
              >

                <Bell size={16} />

                {unreadCount > 0 && (
                  <span className="absolute -right-1.5 -top-1.5 grid size-5.5 place-items-center rounded-full bg-red-500 text-2xs font-semibold leading-none text-white">
                    {unreadCount}
                  </span>
                )}

              </button>
            )}

            {/* MOBILE PROFILE */}

            {currentUser && (
              <button
                type="button"
                onClick={() =>
                  setShowProfileMenu(
                    (value) => !value
                  )
                }
                className="flex size-9 cursor-pointer items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-sm font-semibold text-emerald-600 md:hidden"
              >
                {userInitial}
              </button>
            )}

          </div>

        </div>

        {/* NAVIGATION */}

        <div className="flex flex-col gap-2 md:flex-row md:items-center md:justify-between">

          {/* NAV */}

          <nav className="flex max-w-full gap-1 overflow-x-auto rounded-lg border border-slate-200/80 bg-slate-50 p-1 scrollbar-none">

            {tabs.map((tab) => {

              const isActive =
                activeTab ===
                tab.id;

              return (
                <button
                  key={tab.id}
                  id={`tab_btn_${tab.id}`}
                  type="button"
                  onClick={() =>
                    handleTabChange(
                      tab.id
                    )
                  }
                  className={`relative shrink-0 cursor-pointer rounded-md px-3 py-1.5 text-sm font-medium transition-all duration-150 sm:text-xs ${
                    isActive
                      ? "font-semibold text-slate-900"
                      : "text-slate-600 hover:text-slate-800"
                  }`}
                >

                  {tab.label}

                  {isActive && (
                    <motion.div
                      layoutId="activeTabIndicator"
                      className="absolute inset-0 -z-10 rounded-md border border-slate-300/50 bg-slate-200"
                      transition={{
                        type: "spring",
                        stiffness: 380,
                        damping: 30,
                      }}
                    />
                  )}

                </button>
              );
            })}

          </nav>

          {/* DESKTOP USER AREA */}

          <div className="hidden items-center gap-3 md:flex">

            {/* UTC */}

            <div className="hidden flex-col items-end text-right xl:flex">

              <span className="text-xs text-slate-600">
                Local time
              </span>

              <span className="text-sm font-medium tabular-nums text-slate-700">
                {time || "—"}
              </span>

            </div>

            {currentUser ? (
              <>

                {/* LOCATION */}

                {currentUser.locationName && (
                  <div className="hidden items-center gap-1.5 border-l border-slate-200 pl-3 lg:flex">

                    <MapPin
                      size={13}
                      className="text-slate-600"
                    />

                    <span className="max-w-42.5 truncate text-sm text-slate-600">
                      {
                        currentUser.locationName
                      }
                    </span>

                  </div>
                )}

                {/* NOTIFICATION */}

                <button
                  type="button"
                  onClick={
                    onOpenNotifications
                  }
                  className="relative grid size-9 cursor-pointer place-items-center rounded-lg border border-slate-200 bg-slate-50 text-slate-600 transition hover:bg-slate-100 hover:text-slate-900"
                  title="System Alerts"
                >

                  <Bell size={15} />

                  {unreadCount > 0 && (
                    <span className="absolute -right-1.5 -top-1.5 grid size-5.5 animate-pulse place-items-center rounded-full bg-red-500 text-2xs font-semibold leading-none text-white">
                      {unreadCount}
                    </span>
                  )}

                </button>

                {/* PROFILE */}

                <div className="relative">

                  <button
                    type="button"
                    onClick={() =>
                      setShowProfileMenu(
                        (value) =>
                          !value
                      )
                    }
                    className="flex cursor-pointer items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-left transition-all hover:bg-slate-100"
                  >

                    {/* AVATAR */}

                    <div
                      className={`grid size-7 place-items-center rounded-full border bg-slate-50 text-xs font-semibold ${getRoleColor()} border-current/20`}
                    >
                      {userInitial}
                    </div>

                    {/* USER */}

                    <div className="hidden max-w-30 sm:block">

                      <p className="truncate text-sm font-semibold leading-tight text-slate-800">
                        {
                          currentUser.username
                        }
                      </p>

                      <p
                        className={`truncate text-2xs ${getRoleColor()}`}
                      >
                        {getRoleName()}
                      </p>

                    </div>

                    <ChevronDown
                      size={13}
                      className={`text-slate-600 transition-transform ${
                        showProfileMenu
                          ? "rotate-180"
                          : ""
                      }`}
                    />

                  </button>

                  {/* PROFILE MENU */}

                  <AnimatePresence>

                    {showProfileMenu && (
                      <>
                        {/* BACKDROP */}

                        <div
                          className="fixed inset-0 z-40"
                          onClick={() =>
                            setShowProfileMenu(
                              false
                            )
                          }
                        />

                        {/* MENU */}

                        <motion.div
                          initial={{
                            opacity: 0,
                            y: 8,
                            scale: 0.96,
                          }}
                          animate={{
                            opacity: 1,
                            y: 0,
                            scale: 1,
                          }}
                          exit={{
                            opacity: 0,
                            y: 8,
                            scale: 0.96,
                          }}
                          transition={{
                            duration: 0.15,
                          }}
                          className="absolute right-0 top-11 z-50 w-64 overflow-hidden rounded-xl border border-slate-200 bg-slate-50 shadow-2xl shadow-black/40"
                        >

                          {/* USER DETAILS */}

                          <div className="border-b border-slate-200 p-3">

                            <div className="mb-3 flex items-center gap-2.5">

                              <div
                                className={`grid size-9 place-items-center rounded-full border bg-slate-50 font-semibold ${getRoleColor()} border-current/20`}
                              >
                                {userInitial}
                              </div>

                              <div className="min-w-0">

                                <p className="truncate text-xs font-semibold text-slate-900">
                                  {
                                    currentUser.username
                                  }
                                </p>

                                <p
                                  className={`text-xs ${getRoleColor()}`}
                                >
                                  {
                                    getRoleName()
                                  }
                                </p>

                              </div>

                            </div>

                            <div className="space-y-1.5">

                              <div>

                                <p className="text-xs text-slate-600">
                                  Email
                                </p>

                                <p className="truncate text-sm text-slate-700">
                                  {
                                    currentUser.email
                                  }
                                </p>

                              </div>

                              {currentUser.phone && (
                                <div>

                                  <p className="text-xs text-slate-600">
                                    Mobile
                                  </p>

                                  <p className="text-sm text-slate-700">
                                    {
                                      currentUser.phone
                                    }
                                  </p>

                                </div>
                              )}

                              {currentUser.locationName && (
                                <div>

                                  <p className="text-xs text-slate-600">
                                    Location
                                  </p>

                                  <p className="truncate text-sm text-slate-700">
                                    {
                                      currentUser.locationName
                                    }
                                  </p>

                                </div>
                              )}

                            </div>

                          </div>

                          <div className="p-2">

                            {/* LOGOUT */}

                            <button
                              type="button"
                              onClick={
                                handleLogout
                              }
                              className="mt-1 flex w-full cursor-pointer items-center gap-2 rounded-lg px-2.5 py-2.5 text-left text-xs font-medium text-red-600 transition hover:bg-red-500/10"
                            >

                              <LogOut
                                size={14}
                              />

                              Sign out

                            </button>

                          </div>

                        </motion.div>
                      </>
                    )}

                  </AnimatePresence>

                </div>

              </>
            ) : (
              //guest user

              <button
                type="button"
                onClick={() =>
                  navigate("/login")
                }
                className="flex cursor-pointer items-center gap-1.5 rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 shadow-lg shadow-emerald-500/10 transition hover:bg-emerald-400"
              >

                <User2 size={14} />

                Sign in

              </button>
            )}

          </div>

        </div>

        {/* MOBILE USER INFORMATION */}

        {currentUser && (
          <div className="flex items-center justify-between border-t border-slate-100 pt-2 md:hidden">

            <div className="flex min-w-0 items-center gap-2">

              <div
                className={`grid size-8 shrink-0 place-items-center rounded-full border bg-slate-50 text-sm font-semibold ${getRoleColor()} border-current/20`}
              >
                {userInitial}
              </div>

              <div className="min-w-0">

                <p className="truncate text-sm font-semibold text-slate-800">
                  {
                    currentUser.username
                  }
                </p>

                <p
                  className={`text-2xs ${getRoleColor()}`}
                >
                  {getRoleName()}
                </p>

              </div>

            </div>

            <div className="flex items-center gap-2">

              <span className="text-2xs tabular-nums text-slate-600">
                {time}
              </span>

              <button
                type="button"
                onClick={
                  handleLogout
                }
                className="grid size-7 cursor-pointer place-items-center rounded-lg border border-slate-200 bg-slate-50 text-red-600 hover:bg-red-500/10"
                title="Logout"
              >
                <LogOut size={13} />
              </button>

            </div>

          </div>
        )}

      </div>
    </header>
  );
};

export default Header;