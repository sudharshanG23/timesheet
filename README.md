# 💬 ChatPopup — Role-Based Predefined Q&A

A **standalone, drop-in React/Next.js chat popup component** with role-based predefined questions.

> ✅ No backend required · ✅ No LLM/API calls · ✅ Works with any React project

---

## 📁 File Location

```
Time_Sheet_Frontend/components/shared/ChatPopupStandalone.tsx
```

---

## ⚡ Quick Setup (3 Steps)

### Step 1 — Copy the file

Copy `ChatPopupStandalone.tsx` into your project:

```
your-project/
  components/
    shared/
      ChatPopupStandalone.tsx   ← paste here
```

### Step 2 — Install dependency

```bash
npm install lucide-react
```

### Step 3 — Use it in your layout

```tsx
import { ChatPopup } from "@/components/shared/ChatPopupStandalone";

// Pass the logged-in user's role and name as props
<ChatPopup role="admin" userName="Sudharshan" />
```

---

## 🎭 Role-Based Questions

The component automatically shows different questions based on the `role` prop:

| `role` prop | Questions shown |
|---|---|
| `"admin"` | Add user · Manage roles · Create department · View leave requests · Manage holidays |
| `"projectAdmin"` | Approve leave · Approve timesheet · View team attendance · Add user to project |
| `"employee"` | Apply leave · Clock in/out · Submit timesheet · Check leave balance · View attendance |

---

## 🔌 Props

| Prop | Type | Default | Description |
|---|---|---|---|
| `role` | `"admin" \| "projectAdmin" \| "employee"` | `"employee"` | Determines which predefined questions to show |
| `userName` | `string` | `"there"` | Display name shown in the greeting message |

---

## 🔧 How to Get Role from Your Auth System

Map your project's auth/user object to the `role` prop:

```tsx
// Example — adapt to your project's user object
const role = user.is_admin
  ? "admin"
  : user.role === "Project Admin"
  ? "projectAdmin"
  : "employee";

const userName = user.first_name || user.name || "there";

<ChatPopup role={role} userName={userName} />
```

---

## 🧩 Example — Using with Next.js Layout

```tsx
// app/layout.tsx or your shell/dashboard layout

import { ChatPopup } from "@/components/shared/ChatPopupStandalone";

export default function DashboardLayout({ children }) {
  const { user } = useAuth(); // your auth hook

  const role = user?.is_admin
    ? "admin"
    : user?.role === "Project Admin"
    ? "projectAdmin"
    : "employee";

  return (
    <html>
      <body>
        {children}
        <ChatPopup role={role} userName={user?.first_name} />
      </body>
    </html>
  );
}
```

---

## ✅ What's Included / Excluded

| Feature | Status |
|---|---|
| Role-based predefined questions | ✅ Included |
| Animated greeting with role reveal | ✅ Included |
| Typing indicator animation | ✅ Included |
| Floating chat button | ✅ Included |
| Free-text input / LLM chat | ❌ Not included (predefined only) |
| Backend API calls | ❌ None required |

---

## 📦 Dependencies

| Package | Purpose |
|---|---|
| `react` | Core (already in your project) |
| `lucide-react` | Icons (MessageCircle, Bot, X, Send) |

---

## 🗂 Folder Structure After Integration

```
your-project/
  components/
    shared/
      ChatPopupStandalone.tsx
  app/
    layout.tsx                ← add <ChatPopup /> here
```
