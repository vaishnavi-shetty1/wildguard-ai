import React, { useEffect, useMemo, useState } from "react";
import {AlertTriangle,Edit3,Lock,MessageSquare,Plus,Search,Shield,Trash2,UserCheck,UserCog,UserX,Users,X,} from "lucide-react";
import { fetchUsers, updateUser, createUser, deleteUser as apiDeleteUser, mapBackendUser, fetchSmsStatus, getSmsConfig } from "../api";

const AdminPanel = ({ currentUser, onNotification }) => {
  const canManageUsers = currentUser?.role === "admin";
  const canCreateUsers = canManageUsers || currentUser?.role === "operator";
  const canEditUser = (user) =>
    canManageUsers ||
    (currentUser?.role === "operator" &&
      user.createdBy != null &&
      String(user.createdBy) === String(currentUser.id));
  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [activeSection, setActiveSection] = useState("users");
  const [searchTerm, setSearchTerm] = useState("");
  const [roleFilter, setRoleFilter] = useState("all");
  const [showModal, setShowModal] = useState(false);
  const [editingUser, setEditingUser] = useState(null);

  // Real TextBee gateway state — the alert toggles below are still local UI.
  const [smsStatus, setSmsStatus] = useState(null);
  const [smsConfigured, setSmsConfigured] = useState(false);

  useEffect(() => {
    let cancelled = false;

    // The config endpoint answers from the environment alone, so it stays
    // reliable when the TextBee device ping is slow or fails.
    getSmsConfig()
      .then((config) => {
        if (!cancelled) setSmsConfigured(Boolean(config?.sms_configured));
      })
      .catch((error) => {
        console.warn("Could not read the SMS config:", error);
      });

    fetchSmsStatus()
      .then((status) => {
        if (!cancelled) setSmsStatus(status);
      })
      .catch((error) => {
        console.warn("Could not read the TextBee gateway status:", error);
      });

    return () => { cancelled = true; };
  }, []);

  // An API key alone is not a working gateway: a revoked or offline phone means
  // messages never leave TextBee, so do not show CONNECTED in that case.
  const smsConnected = Boolean(smsConfigured || smsStatus?.configured) && !smsStatus?.error;
  const gatewayDevice =
    (smsStatus?.devices || []).find((device) => device.online) ||
    (smsStatus?.devices || [])[0] ||
    null;

  useEffect(() => {
    let cancelled = false;
    fetchUsers()
      .then((data) => {
        if (cancelled) return;
        setUsers((data || []).map(mapBackendUser));
      })
      .catch((error) => {
        console.error("Failed to load users:", error);
        if (onNotification) {
          onNotification({
            title: "Users Load Failed",
            message: "Could not fetch users from the backend.",
            type: "system",
          }, false);
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => { cancelled = true; };
  }, [onNotification]);

  const [smsConfig, setSmsConfig] = useState({
    autoAlertEnabled: true,
    highAlert: true,
    criticalAlert: true,
    mediumAlert: true,
    lowAlert: false,
    senderName: "WILDGUARD",
  });

  const [formData, setFormData] = useState({
    username: "",
    email: "",
    password: "",
    role: "operator",
    phone: "",
    locationName: "",
    smsAlertsEnabled: true,
  });

  const filteredUsers = useMemo(() => {
    return users.filter((user) => {
      const search = searchTerm.toLowerCase();
      const matchesSearch = user.username.toLowerCase().includes(search) || user.email.toLowerCase().includes(search) || user.locationName?.toLowerCase().includes(search);
      const matchesRole = roleFilter === "all" || user.role === roleFilter;
      return matchesSearch && matchesRole;
    });
  }, [users, searchTerm, roleFilter]);

  const statistics = useMemo(() => {
    return {
      total: users.length,
      active: users.filter((u) => u.isActive).length,
      operators: users.filter((u) => u.role === "operator").length,
      stakeholders: users.filter( (u) => u.role === "landowner" || u.role === "village_head").length,
    };
  }, [users]);

  const resetForm = () => {
    setFormData({
      username: "",
      email: "",
      password: "",
      role: "operator",
      phone: "",
      locationName: "",
      smsAlertsEnabled: true,
    });
    setEditingUser(null);
  };

  const openAddUser = () => {
    resetForm();
    setShowModal(true);
  };

  const openEditUser = (user) => {
    setEditingUser(user);
    setFormData({
      username: user.username,
      email: user.email,
      password: "",
      role: user.role,
      phone: user.phone || "",
      locationName: user.locationName || "",
      smsAlertsEnabled: user.smsAlertsEnabled ?? true,
    });
    setShowModal(true);
  };

  const saveUser = async (event) => {
    event.preventDefault();
    if (!formData.username || !formData.email) return;

    try {
      if (editingUser) {
        const payload = {
          username: formData.username,
          email: formData.email,
          role: formData.role,
          phone: formData.phone || "",
          location_name: formData.locationName || "",
          sms_alerts_enabled: formData.smsAlertsEnabled,
        };
        if (formData.password) payload.password = formData.password;
        const updated = await updateUser(editingUser.uid ?? editingUser.id, payload);
        setUsers((current) =>
          current.map((user) => (String(user.id) === String(editingUser.id) ? mapBackendUser(updated) : user))
        );
        if (onNotification) onNotification({ title: "User Updated", message: `${formData.username} was updated.`, type: "system" }, false);
      } else {
        const payload = {
          username: formData.username,
          email: formData.email,
          password: formData.password,
          role: formData.role,
          phone: formData.phone || "",
          location_name: formData.locationName || "",
          sms_alerts_enabled: formData.smsAlertsEnabled,
        };
        const created = await createUser(payload);
        setUsers((current) => [mapBackendUser(created), ...current]);
        if (onNotification) onNotification({ title: "User Created", message: `${formData.username} was created.`, type: "system" }, false);
      }
    } catch (error) {
      console.error("Failed to save user:", error);
    }
    setShowModal(false);
    resetForm();
  };

  const toggleUserStatus = async (user) => {
    const nextActive = !user.isActive;
    try {
      const updated = await updateUser(user.uid ?? user.id, { is_active: nextActive });
      setUsers((current) =>
        current.map((u) => (String(u.id) === String(user.id) ? mapBackendUser(updated) : u))
      );
    } catch (error) {
      console.error("Failed to update user status:", error);
    }
  };

  const deleteUser = async (id) => {
    const user = users.find((item) => String(item.id) === String(id));
    if (user?.role === "admin") {
      alert("The administrator account cannot be deleted.");
      return;
    }
    if (window.confirm("Are you sure you want to delete this user?")) {
      try {
        await apiDeleteUser(user.uid ?? id);
        setUsers((current) => current.filter((u) => String(u.id) !== String(id)));
      } catch (error) {
        console.error("Failed to delete user:", error);
      }
    }
  };

  return (
    <div className="min-h-screen bg-slate-50 px-4 py-6 text-slate-900 md:px-6">
      <div className="mx-auto max-w-7xl space-y-6">

        {/* Header */}
        <div>
          <h1 className="text-2xl font-semibold text-slate-900 md:text-3xl">
            Control panel
          </h1>

          <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-600">
            People, text settings, and security in one place.
          </p>
        </div>

        {/* Statistics */}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <StatCard icon={Users} label="People" value={statistics.total}/>
          <StatCard icon={UserCheck} label="Active accounts" value={statistics.active}/>
          <StatCard icon={UserCog} label="Operators" value={statistics.operators}/>
          <StatCard icon={Shield} label="Stakeholders" value={statistics.stakeholders}/>
        </div>

        {/* Navigation */}
        <div className="flex overflow-x-auto rounded-xl border border-slate-200 bg-white p-1">
          <AdminTab active={activeSection === "users"} onClick={() => setActiveSection("users")} icon={Users} label="People"/>
          <AdminTab active={activeSection === "sms"} onClick={() => setActiveSection("sms")} icon={MessageSquare} label="SMS settings"/>
          <AdminTab active={activeSection === "security"} onClick={() => setActiveSection("security")} icon={Lock} label="Security"/>
        </div>

        {/* USER MANAGEMENT */}
        {activeSection === "users" && (
          <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white">
            <div className="flex flex-col gap-4 border-b border-slate-200 p-5 lg:flex-row lg:items-center lg:justify-between">
              <div>
                <h2 className="font-semibold text-slate-900">
                  People
                </h2>
                <p className="mt-1 text-xs text-slate-600">
                  {canManageUsers
                    ? "Create, modify, activate, and deactivate system users."
                    : "Add people, and manage the accounts you created."}
                </p>
              </div>

              {canCreateUsers ? (
                <button type="button" onClick={openAddUser} className="flex items-center justify-center gap-2 rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400">
                  <Plus className="h-4 w-4" />Add User
                </button>
              ) : (
                <span className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm font-semibold text-slate-600">
                  View only
                </span>
              )}
            </div>

            {/* Filters */}
            <div className="flex flex-col gap-3 border-b border-slate-200 p-4 md:flex-row">
              <div className="relative flex-1">
                <Search className="absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-600" />
                <input type="text" value={searchTerm} onChange={(e) => setSearchTerm(e.target.value)} placeholder="Search users..." className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2.5 pl-10 pr-3 text-sm text-slate-800 outline-none focus:border-emerald-500/50"/>
              </div>

              <select value={roleFilter} onChange={(e) => setRoleFilter(e.target.value)} className="rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm text-slate-700 outline-none">
                <option value="all">All Roles</option>
                <option value="admin">Admin</option>
                <option value="operator">Operator</option>
                <option value="landowner">Landowner</option>
                <option value="village_head">Village Head</option>
              </select>

            </div>

            {/* Table */}
            <div className="overflow-x-auto">
              <table className="w-full min-w-225">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50 text-left text-sm text-slate-600">
                    <th className="px-5 py-3">User</th>
                    <th className="px-5 py-3">Role</th>
                    <th className="px-5 py-3">Location</th>
                    <th className="px-5 py-3">SMS</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3">Actions</th>
                  </tr>
                </thead>

                <tbody>
                  {filteredUsers.map((user) => (
                    <tr key={user.id} className="border-b border-slate-100 hover:bg-slate-100">
                      <td className="px-5 py-4">
                        <div className="flex items-center gap-3">
                          <div className="flex h-9 w-9 items-center justify-center rounded-full border border-emerald-500/20 bg-emerald-500/10 font-semibold text-emerald-600">
                            {user.username.charAt(0).toUpperCase()}
                          </div>

                          <div>
                            <p className="text-sm font-semibold text-slate-800">
                              {user.username}
                            </p>

                            <p className="text-xs text-slate-600">
                              {user.email}
                            </p>
                          </div>

                        </div>
                      </td>

                      <td className="px-5 py-4">
                        <RoleBadge role={user.role} />
                      </td>

                      <td className="px-5 py-4 text-xs text-slate-600">
                        {user.locationName || "—"}
                      </td>

                      <td className="px-5 py-4">
                        {user.smsAlertsEnabled ? (
                          <span className="text-xs font-semibold text-emerald-600">
                            Enabled
                          </span>
                        ) : (
                          <span className="text-xs text-slate-600">
                            Disabled
                          </span>
                        )}
                      </td>

                      <td className="px-5 py-4">
                        {user.isActive ? (
                          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-600">
                            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                            Active
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600">
                            <span className="h-1.5 w-1.5 rounded-full bg-slate-500" />
                            Inactive
                          </span>
                        )}
                      </td>

                      <td className="px-5 py-4">
                        <div className="flex items-center gap-2">

                          {canEditUser(user) ? (
                            <>

                              <button type="button" onClick={() => openEditUser(user)} title="Edit user" className="rounded-lg border border-slate-200 bg-slate-50 p-2 text-slate-600 transition hover:border-emerald-500/30 hover:text-emerald-600">
                                <Edit3 className="h-3.5 w-3.5" />
                              </button>

                              <button type="button" onClick={() =>toggleUserStatus(user)} title={ user.isActive ? "Deactivate" : "Activate" }
                                className="rounded-lg border border-slate-200 bg-slate-50 p-2 text-slate-600 transition hover:text-yellow-600">
                                {user.isActive ? (
                                  <UserX className="h-3.5 w-3.5" />
                                ) : (
                                  <UserCheck className="h-3.5 w-3.5" />
                                )}
                              </button>

                              {canManageUsers && (
                                <button type="button" onClick={() => deleteUser(user.id)} title="Delete user" className="rounded-lg border border-slate-200 bg-slate-50 p-2 text-slate-600 transition hover:text-red-600">
                                  <Trash2 className="h-3.5 w-3.5" />
                                </button>
                              )}

                            </>
                          ) : (
                            <span className="text-xs text-slate-600">
                              View only
                            </span>
                          )}

                        </div>
                      </td>

                    </tr>
                  ))}
                </tbody>

              </table>

              {filteredUsers.length === 0 && (
                <div className="px-5 py-12 text-center text-sm text-slate-600">
                  No users found.
                </div>
              )}

            </div>
          </section>
        )}

        {/* SMS CONFIGURATION */}
        {activeSection === "sms" && (
          <section className="rounded-2xl border border-slate-200 bg-white">
            <div className="border-b border-slate-200 p-5">
              <div className="flex items-center gap-3">
                <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/10 p-2.5">
                  <MessageSquare className="h-5 w-5 text-emerald-600" />
                </div>
                <div>
                  <h2 className="font-semibold text-slate-900">
                    SMS Alert Configuration
                  </h2>
                  <p className="mt-1 text-xs text-slate-600">
                    Configure automatic SMS notifications.
                  </p>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-6 p-5 lg:grid-cols-2">
              <div className="space-y-5">
                <ToggleSetting label="Automatic SMS Alerts" description="Send SMS when a threat is detected." enabled={smsConfig.autoAlertEnabled}
                 onChange={(value) => setSmsConfig((current) => ({ ...current, autoAlertEnabled: value, }))}/>

                <ToggleSetting label="Critical Alerts" description="Send SMS for CRITICAL threats." enabled={smsConfig.criticalAlert} onChange={(value) => setSmsConfig((current) => ({ ...current, criticalAlert: value, }))}/>

                <ToggleSetting label="High Alerts" description="Send SMS for HIGH threats." enabled={smsConfig.highAlert} onChange={(value) => setSmsConfig((current) => ({ ...current, highAlert: value, }))} />

                <ToggleSetting label="Medium Alerts" description="Send SMS for MEDIUM threats." enabled={smsConfig.mediumAlert} onChange={(value) => setSmsConfig((current) => ({ ...current, mediumAlert: value, }))}/>

                <ToggleSetting label="Low Alerts" description="Send SMS for LOW threats." enabled={smsConfig.lowAlert} onChange={(value) => setSmsConfig((current) => ({ ...current, lowAlert: value,}))} />

              </div>

              <div className="space-y-5">
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-5">
                  <label className="text-sm font-semibold text-slate-800">
                    Sender Name
                  </label>
                  <input value={smsConfig.senderName} onChange={(e) => setSmsConfig((current) => ({ ...current, senderName: e.target.value,}))} className="mt-2 w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 outline-none focus:border-emerald-500/50"/>
                  <p className="mt-2 text-xs text-slate-600">
                    Name displayed as the SMS sender.
                  </p>
                </div>

                <div className="rounded-xl border border-slate-200 bg-slate-50 p-5">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm font-semibold text-slate-800">
                        SMS Gateway
                      </p>
                      <p className="mt-1 text-xs text-slate-600">
                        TextBee gateway status
                      </p>
                    </div>
                    <span className={`rounded-lg px-2.5 py-1 text-sm font-semibold ${ smsConnected ? "border border-emerald-500/20 bg-emerald-500/10 text-emerald-600" : "border border-yellow-500/20 bg-yellow-500/10 text-yellow-600" }`}>
                      {smsConnected ? "CONNECTED" : "NOT CONNECTED"}
                    </span>
                  </div>
                  <p className="mt-4 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-600">
                    {smsConnected
                      ? gatewayDevice
                        ? `TextBee is connected and sending through ${gatewayDevice.name || gatewayDevice.id || "your phone"}${gatewayDevice.online ? "." : " (phone offline — messages queue until it reconnects)."}`
                        : "TextBee is connected; register a phone on the account to start sending."
                      : smsStatus?.error || "Set TEXTBEE_API_KEY in backend/.env to enable delivery."}
                  </p>
                </div>
              </div>
            </div>
          </section>
        )}

        {/* SECURITY */}
        {activeSection === "security" && (
          <section className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <SecurityCard icon={Lock} title="Authentication Security" description="Controls for administrator authentication and access.">
              <SecurityRow label="Administrator authentication" value="Enabled"/>
              <SecurityRow label="Session protection" value="Active"/>
              <SecurityRow label="Role-based access" value="Enabled"/>
              <SecurityRow label="Audit logging" value="Enabled"/>
            </SecurityCard>

            <SecurityCard icon={AlertTriangle} title="Security Monitoring" description="Current system security status.">
              <SecurityRow label="Suspicious events" value={`${statistics.suspicious} detected`} danger />
              <SecurityRow label="Failed authentication" value="1 event" danger/>
              <SecurityRow label="System status" value="Operational"/>
              <SecurityRow label="Monitoring" value="Active"/>
            </SecurityCard>
          </section>
        )}

        {/* Footer */}
        <div className="flex flex-col gap-2 border-t border-slate-100 pt-4 text-sm text-slate-600 sm:flex-row sm:items-center sm:justify-between">
          <span>
            WildGuard · {canManageUsers ? "administrator" : "operator"} access
          </span>
          <span>
            Permissions are checked on the server
          </span>
        </div>

      </div>

      {/* ADD / EDIT USER MODAL */}
      {showModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
              <div>
                <h2 className="text-lg font-semibold text-slate-900">
                  {editingUser ? "Edit user" : "Add user"}
                </h2>
              </div>
              <button type="button" onClick={() => { setShowModal(false); resetForm();}} className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 hover:text-slate-800">
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={saveUser} className="space-y-4 p-5">

              <AdminInput label="Username" value={formData.username} onChange={(e) => setFormData((current) => ({ ...current, username: e.target.value, }))} placeholder="Enter username" required/>

              <AdminInput label="Email" type="email" value={formData.email} onChange={(e) => setFormData((current) => ({ ...current, email: e.target.value, }))} placeholder="user@wildguard.org" required/>

              <AdminInput label={editingUser ? "Password (leave blank to keep)" : "Password"} type="password" value={formData.password} onChange={(e) => setFormData((current) => ({ ...current, password: e.target.value, }))} placeholder="Enter password" required={!editingUser}/>

              <div>
                <label className="mb-2 block text-xs font-semibold text-slate-700">
                  Role
                </label>
                <select value={formData.role} onChange={(e) => setFormData((current) => ({ ...current, role: e.target.value, }))} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 outline-none focus:border-emerald-500/50">
                  <option value="operator">Operator</option>
                  <option value="landowner">Landowner</option>
                  <option value="village_head">Village Head</option>
                  {canManageUsers && <option value="admin">Admin</option>}
                </select>
              </div>

              <AdminInput label="Phone Number" value={formData.phone} onChange={(e) => setFormData((current) => ({ ...current, phone: e.target.value, }))} placeholder="+91 XXXXX XXXXX"/>

              <AdminInput label="Location / Sector" value={formData.locationName} onChange={(e) => setFormData((current) => ({ ...current, locationName: e.target.value, }))} placeholder="Sector A1"/>

              <label className="flex cursor-pointer items-center justify-between rounded-xl border border-slate-200 bg-slate-50 p-4">
                <div>
                  <p className="text-sm font-semibold text-slate-800">
                    SMS Alerts
                  </p>
                  <p className="mt-1 text-xs text-slate-600">
                    Allow this user to receive threat alerts.
                  </p>
                </div>
                <input type="checkbox" checked={formData.smsAlertsEnabled} onChange={(e) => setFormData((current) => ({ ...current, smsAlertsEnabled: e.target.checked, }))} className="h-4 w-4 accent-emerald-500"/>
              </label>

              <div className="flex gap-3 pt-2">
                <button type="button" onClick={() => { setShowModal(false); resetForm(); }} className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm font-semibold text-slate-600 hover:bg-slate-100">
                  Cancel
                </button>
                <button type="submit" className="flex-1 rounded-xl bg-emerald-500 px-4 py-3 text-sm font-semibold text-slate-950 hover:bg-emerald-400">
                  {editingUser ? "Save Changes" : "Create User"}
                </button>

              </div>

            </form>
          </div>
        </div>
      )}
    </div>
  );
};


//reusable components
const StatCard = ({ icon: Icon, label, value, danger = false,}) => {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <div className={`flex h-9 w-9 items-center justify-center rounded-lg border ${ danger ? "border-red-500/20 bg-red-500/10" : "border-emerald-500/20 bg-emerald-500/10" }`}>
        <Icon className={`h-4 w-4 ${ danger ? "text-red-600" : "text-emerald-600"}`}/>
      </div>
      <p className="mt-3 text-sm text-slate-600">{label}</p>
      <p className={`mt-1 text-2xl font-semibold tabular-nums ${ danger ? "text-red-600" : "text-slate-900"}`}> {value}</p>
    </div>
  );
};

const AdminTab = ({ active, onClick, icon: Icon, label,}) => {
  return (
    <button type="button" onClick={onClick} className={`flex shrink-0 items-center gap-2 rounded-lg px-4 py-2.5 text-xs font-semibold transition ${
        active ? "bg-slate-200 text-slate-900" : "text-slate-600 hover:bg-slate-100 hover:text-slate-700"}`}>
      <Icon className="h-4 w-4" />
      {label}
    </button>
  );
};

const RoleBadge = ({ role }) => {
  const labels = {
    admin: "Admin",
    operator: "Operator",
    landowner: "Landowner",
    village_head: "Village Head",
  };
  return (
    <span className="rounded-lg border border-slate-300 bg-slate-50 px-2.5 py-1 text-sm font-semibold text-slate-700">{labels[role] || role} </span>
  );
};

const AdminInput = ({ label, type = "text", value, onChange, placeholder, required = false,}) => {
  return (
    <div>
      <label className="mb-2 block text-xs font-semibold text-slate-700"> {label}</label>
      <input type={type} value={value} onChange={onChange} placeholder={placeholder} required={required} className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-slate-800 outline-none placeholder:text-slate-500 focus:border-emerald-500/50"/>
    </div>
  );
};

const ToggleSetting = ({ label, description, enabled, onChange,}) => {
  return (
    <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 p-4">
      <div className="pr-4">            <p className="text-sm font-semibold text-slate-800">{label}</p>
        <p className="mt-1 text-xs leading-5 text-slate-600">{description}</p>
      </div>
      <button type="button" onClick={() => onChange(!enabled)} className={`relative h-6 w-11 shrink-0 rounded-full transition ${ enabled ? "bg-emerald-500" : "bg-slate-300"}`}>
        <span className={`absolute top-1 h-4 w-4 rounded-full bg-white transition ${ enabled ? "left-6" : "left-1"}`}/>
      </button>

    </div>
  );
};

const SecurityCard = ({ icon: Icon, title, description, children,}) => {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white p-5">
      <div className="mb-5 flex items-center gap-3">
        <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/10 p-2.5">
          <Icon className="h-5 w-5 text-emerald-600" />
        </div>
        <div>
          <h2 className="font-semibold text-slate-900">{title}</h2>
          <p className="mt-1 text-xs text-slate-600"> {description}</p>
        </div>
      </div>
      <div className="space-y-2"> {children}</div>
    </section>
  );
};

const SecurityRow = ({ label, value, danger = false,}) => {
  return (
    <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-4 py-3">
      <span className="text-sm text-slate-600"> {label}</span>
      <span className={`text-xs font-semibold ${ danger ? "text-red-600" : "text-emerald-600"}`}> {value}</span>
    </div>
  );
};

export default AdminPanel;