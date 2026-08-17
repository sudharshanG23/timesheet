"use client";

import { useState } from "react";
import { RolesTable } from "@/components/roles/RolesTable";
import { AddRoleModal } from "@/components/roles/AddRoleModal";
import type { Role } from "@/types/api";

export default function RolesPage() {
  const [modalOpen, setModalOpen] = useState(false);
  const [editRole, setEditRole] = useState<Role | null>(null);
  const [refreshKey, setRefreshKey] = useState(0);

  const openAdd = () => {
    setEditRole(null);
    setModalOpen(true);
  };

  const openEdit = (role: Role) => {
    setEditRole(role);
    setModalOpen(true);
  };

  const handleSaved = () => {
    setModalOpen(false);
    setEditRole(null);
    setRefreshKey((k) => k + 1);
  };

  return (
    <div className="space-y-5">
      {/* Page Header */}
      <div>
        <h1 className="text-2xl font-bold text-foreground">Roles</h1>
        <p className="mt-1 text-sm text-foreground/55">
          Define roles and set their menu permissions (what pages they can see).
        </p>
      </div>

      {/* Table */}
      <RolesTable
        onAddRole={openAdd}
        onEditRole={openEdit}
        refreshKey={refreshKey}
      />

      {/* Modal */}
      {modalOpen && (
        <AddRoleModal
          editRole={editRole}
          onClose={() => { setModalOpen(false); setEditRole(null); }}
          onSaved={handleSaved}
        />
      )}
    </div>
  );
}
