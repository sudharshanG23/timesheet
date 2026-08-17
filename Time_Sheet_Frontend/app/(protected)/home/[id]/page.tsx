import { redirect } from "next/navigation";

export default function ProjectHomeRedirect({
    params,
}: {
    params: { id: string };
}) {
    redirect(`/home?project_id=${encodeURIComponent(params.id)}`);
}
