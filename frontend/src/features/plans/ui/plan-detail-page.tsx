import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";
import { Mic, MessagesSquare, RefreshCw, Check, ArrowLeft, Sparkles, FileText } from "lucide-react";
import { PageHeader, StatusBadge } from "@/shared/ui/page-header";
import { Button } from "@/shared/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/shared/ui/card";
import { PointList } from "@/shared/ui/point-list";
import { Progress } from "@/shared/ui/progress";
import { Skeleton } from "@/shared/ui/skeleton";
import { Select } from "@/shared/ui/select";
import { Textarea } from "@/shared/ui/textarea";
import { useResumes } from "@/features/resumes";
import { errorMessage } from "@/shared/api";
import { cn } from "@/shared/lib/utils";
import {
  asStringArray,
  PACK_SECTIONS,
  techTagsOf,
  type PackSectionKey,
  type Plan,
  type PreparationPack,
} from "../lib/plan";
import {
  useConfirmPack,
  useGeneratePack,
  usePlan,
  useRegenerateSection,
  useUpdatePack,
  useUpdatePlan,
} from "../api/plans";

export function PlanDetailPage() {
  const { planId } = useParams();
  const navigate = useNavigate();
  const id = planId ? Number(planId) : null;
  // 准备包生成中由 usePlan 按退避间隔轮询（2s 起，封顶 10s，后台标签页暂停），生成结束自动停止
  const planQuery = usePlan(id);
  const plan = planQuery.data ?? null;
  const generatePack = useGeneratePack(id ?? 0);
  const regenerateSection = useRegenerateSection(id ?? 0);
  const confirmPackMutation = useConfirmPack(id ?? 0);
  const updatePack = useUpdatePack(id ?? 0);
  const [actionError, setActionError] = useState("");
  const [busySection, setBusySection] = useState<PackSectionKey | null>(null);
  const error = actionError || (planQuery.isError ? errorMessage(planQuery.error, "计划加载失败，请稍后重试") : "");
  const confirming = confirmPackMutation.isPending;

  const pack: PreparationPack | null = plan?.packs?.length
    ? plan.packs[plan.packs.length - 1]
    : null;

  async function regenerate(field: PackSectionKey) {
    if (!id || !pack) return;
    setBusySection(field);
    setActionError("");
    try {
      await regenerateSection.mutateAsync({ packId: pack.pack_id, field });
    } catch (err) {
      setActionError(errorMessage(err, "重生成失败"));
    } finally {
      setBusySection(null);
    }
  }

  async function confirmPack() {
    if (!id || !pack) return;
    setActionError("");
    try {
      await confirmPackMutation.mutateAsync(pack.pack_id);
    } catch (err) {
      setActionError(errorMessage(err, "确认失败"));
    }
  }

  async function saveSection(field: PackSectionKey, value: string) {
    if (!id || !pack) return;
    setActionError("");
    try {
      await updatePack.mutateAsync({ packId: pack.pack_id, changes: { [field]: value } });
    } catch (err) {
      setActionError(errorMessage(err, "保存失败"));
    }
  }

  if (!plan && !error) {
    return (
      <div className="px-4 py-5 md:px-6">
        <Skeleton className="h-10 w-64" />
        <div className="mt-4 grid gap-3 lg:grid-cols-2">
          <Skeleton className="h-48" />
          <Skeleton className="h-48" />
        </div>
      </div>
    );
  }

  return (
    <>
      <PageHeader
        title={plan ? `${plan.company_name} · ${plan.position_name}` : "计划详情"}
        description={plan?.level ? `目标级别：${plan.level}` : undefined}
        actions={
          <>
            <Button variant="ghost" size="sm" onClick={() => navigate("/applicant/interview-plans")}>
              <ArrowLeft />
              返回列表
            </Button>
            <Button asChild size="sm" variant="subtle">
              <Link to={`/applicant/copilot?plan_id=${id}`} title="实时 Copilot">
                <Mic />
                开始面试
              </Link>
            </Button>
            <Button asChild size="sm" variant="subtle">
              <Link to={`/applicant/mock-interview?plan_id=${id}`}>
                <MessagesSquare />
                模拟面试
              </Link>
            </Button>
          </>
        }
      />
      <div className="flex flex-col gap-4 px-4 py-5 md:px-6">
        {error ? (
          <p role="alert" className="text-sm text-destructive">
            {error}
          </p>
        ) : null}

        {/* 准备进度：Progress + 时间线（P2 遗留项） */}
        {plan ? <PrepTimeline plan={plan} pack={pack} /> : null}

        {/* 岗位档案 */}
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>岗位档案</CardTitle>
              {plan ? <StatusBadge state={plan.status === "archived" ? "archived" : (plan.preparation_status ?? "none")} /> : null}
            </div>
          </CardHeader>
          <CardContent className="flex flex-col gap-3 text-sm">
            {plan ? <ResumeLink plan={plan} /> : null}
            <div>
              <div className="text-xs font-medium text-muted-foreground">JD</div>
              <p className="mt-1 whitespace-pre-wrap leading-relaxed">{plan?.job_description}</p>
            </div>
            {plan?.extra_requirements ? (
              <div>
                <div className="text-xs font-medium text-muted-foreground">补充要求</div>
                <p className="mt-1 whitespace-pre-wrap leading-relaxed">{plan.extra_requirements}</p>
              </div>
            ) : null}
            {plan && techTagsOf(plan).length ? (
              <div className="flex flex-wrap gap-1">
                {techTagsOf(plan).map((tag) => (
                  <span key={tag} className="rounded-sm bg-muted px-1.5 py-0.5 text-xs text-muted-foreground">
                    {tag}
                  </span>
                ))}
              </div>
            ) : null}
          </CardContent>
        </Card>

        {/* 准备包 */}
        {!pack && plan ? (
          <Card>
            <CardContent className="flex flex-col items-center gap-3 py-10 text-center">
              <Sparkles className="size-8 text-primary" />
              <p className="text-sm text-muted-foreground">
                {plan.preparation_status === "generating" || plan.status === "generating"
                  ? "准备包生成中…"
                  : "还没有准备包。"}
              </p>
              {!plan.resume_id ? (
                <p className="text-xs text-muted-foreground">准备包基于简历事实生成，请先在上方「关联简历」。</p>
              ) : null}
              {plan.preparation_status !== "generating" ? (
                <Button
                  disabled={!plan.resume_id}
                  loading={generatePack.isPending}
                  onClick={async () => {
                    setActionError("");
                    try {
                      await generatePack.mutateAsync();
                    } catch (err) {
                      setActionError(errorMessage(err, "生成失败"));
                    }
                  }}
                >
                  <Sparkles />
                  生成准备包
                </Button>
              ) : null}
            </CardContent>
          </Card>
        ) : null}

        {pack ? (
          <>
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm text-muted-foreground">
                准备包 v{pack.version}
                <StatusBadge state={pack.status} />
              </div>
              {pack.status !== "confirmed" ? (
                <Button size="sm" onClick={confirmPack} disabled={confirming}>
                  <Check />
                  {confirming ? "确认中…" : "确认准备包"}
                </Button>
              ) : null}
            </div>
            <div className="grid gap-3 lg:grid-cols-2">
              {PACK_SECTIONS.map(({ key, label, isArray }) => {
                const value = (pack[key as keyof PreparationPack] as string | string[] | null) ?? null;
                const items = isArray ? asStringArray(value) : [];
                return (
                  <Card key={key}>
                    <CardHeader>
                      <div className="flex items-center justify-between">
                        <CardTitle className="text-sm">{label}</CardTitle>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => regenerate(key)}
                          disabled={busySection === key}
                        >
                          <RefreshCw />
                          {busySection === key ? "生成中…" : "重生成"}
                        </Button>
                      </div>
                    </CardHeader>
                    <CardContent>
                      {isArray ? (
                        items.length ? (
                          // 要点区沿用 copilot 回答卡片的视觉语言
                          <PointList points={items} />
                        ) : (
                          <p className="text-sm text-faint">暂无内容</p>
                        )
                      ) : (
                        <SectionText
                          value={typeof value === "string" ? value : ""}
                          onSave={(v) => saveSection(key, v)}
                        />
                      )}
                    </CardContent>
                  </Card>
                );
              })}
            </div>
          </>
        ) : null}
      </div>
    </>
  );
}

/** 关联简历：准备包 / 实时辅助 / 模拟面试 / 简历优化都以计划关联的简历为事实来源。 */
function ResumeLink({ plan }: { plan: Plan }) {
  const resumes = [...(useResumes().data ?? [])].sort((a, b) => b.resume_id - a.resume_id);
  const updatePlan = useUpdatePlan(plan.plan_id);
  const linked = resumes.find((resume) => resume.resume_id === plan.resume_id);
  const linkedName = plan.resume_filename ?? linked?.filename ?? (plan.resume_id ? `简历 #${plan.resume_id}` : "");
  const [editing, setEditing] = useState(false);
  const [selected, setSelected] = useState("");
  const [error, setError] = useState("");
  const choice = selected || String(resumes.find((r) => r.resume_id !== plan.resume_id)?.resume_id ?? resumes[0]?.resume_id ?? "");

  async function link() {
    if (!choice) return;
    setError("");
    try {
      await updatePlan.mutateAsync({ resume_id: Number(choice) });
      setEditing(false);
    } catch (err) {
      setError(errorMessage(err, "关联失败，请稍后重试"));
    }
  }

  if (plan.resume_id && !editing) {
    return (
      <div className="flex items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2">
          <FileText className="size-4 shrink-0 text-muted-foreground" aria-hidden />
          <span className="text-xs font-medium text-muted-foreground">关联简历</span>
          <span className="truncate">{linkedName}</span>
        </div>
        {resumes.length > 1 ? (
          <Button size="sm" variant="ghost" onClick={() => setEditing(true)}>
            更换
          </Button>
        ) : null}
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2 rounded-md border border-warning-accent/40 bg-warning-soft p-3">
      <div className="text-sm font-medium">{plan.resume_id ? "更换关联简历" : "尚未关联简历"}</div>
      {resumes.length === 0 ? (
        <p className="text-xs text-muted-foreground">
          还没有简历。
          <Link to="/applicant/resumes" className="text-primary-text hover:underline">
            去简历中心上传
          </Link>
          后回到这里关联。
        </p>
      ) : (
        <div className="flex flex-wrap items-center gap-2">
          <div className="min-w-48 flex-1">
            <Select aria-label="选择简历" value={choice} onChange={(e) => setSelected(e.target.value)}>
              {resumes.map((resume) => (
                <option key={resume.resume_id} value={resume.resume_id}>
                  {resume.filename}
                </option>
              ))}
            </Select>
          </div>
          <Button size="sm" loading={updatePlan.isPending} onClick={link}>
            关联
          </Button>
          {editing ? (
            <Button size="sm" variant="ghost" onClick={() => setEditing(false)}>
              取消
            </Button>
          ) : null}
        </div>
      )}
      {error ? (
        <p role="alert" className="text-xs text-destructive-text">
          {error}
        </p>
      ) : null}
    </div>
  );
}

/** 自我介绍等文本区块：失焦保存非空修改。 */
function SectionText({ value, onSave }: { value: string; onSave: (v: string) => void }) {
  const [text, setText] = useState(value);
  useEffect(() => setText(value), [value]);
  return (
    <Textarea
      value={text}
      rows={5}
      onChange={(e) => setText(e.target.value)}
      onBlur={() => {
        if (text.trim() && text !== value) onSave(text.trim());
      }}
    />
  );
}

// 准备主流程五阶段：done 由计划/准备包状态推导，实战与复盘在本页无数据，保持待办
const TIMELINE_STAGES = [
  { key: "created", label: "计划创建" },
  { key: "pack", label: "准备包生成" },
  { key: "confirmed", label: "确认就绪" },
  { key: "interview", label: "实战面试" },
  { key: "review", label: "复盘沉淀" },
] as const;

type StageState = "done" | "active" | "todo";

function timelineStates(plan: Plan, pack: PreparationPack | null): StageState[] {
  const generating = plan.preparation_status === "generating" || plan.status === "generating";
  const hasPack = !!pack;
  const confirmed = pack?.status === "confirmed";
  return TIMELINE_STAGES.map((_, i): StageState => {
    if (i === 0) return "done";
    if (i === 1) return hasPack ? "done" : generating ? "active" : "todo";
    if (i === 2) return confirmed ? "done" : hasPack ? "active" : "todo";
    return "todo";
  });
}

/** 准备进度卡：品牌渐变 Progress + 横向时间线（当前阶段呼吸灯） */
function PrepTimeline({ plan, pack }: { plan: Plan; pack: PreparationPack | null }) {
  const states = timelineStates(plan, pack);
  const doneCount = states.filter((s) => s === "done").length;
  const percent = Math.round((doneCount / (TIMELINE_STAGES.length - 1)) * 100);
  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle>准备进度</CardTitle>
          <span className="text-xs tabular-nums text-faint">{percent}%</span>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <Progress value={percent} ariaLabel={`准备进度 ${percent}%`} />
        <ol className="flex">
          {TIMELINE_STAGES.map((stage, i) => {
            const st = states[i];
            return (
              <li key={stage.key} className="relative flex flex-1 flex-col items-center">
                {i > 0 ? (
                  <span
                    aria-hidden
                    className={cn(
                      "absolute right-1/2 top-[7px] h-px w-full",
                      states[i - 1] === "done" ? "bg-primary" : "bg-border-strong",
                    )}
                  />
                ) : null}
                <span
                  className={cn(
                    "relative z-10 flex size-4 items-center justify-center rounded-full border-2",
                    st === "done" && "border-primary bg-primary text-primary-foreground",
                    st === "active" && "border-primary bg-background text-primary",
                    st === "todo" && "border-border-strong bg-background text-faint",
                  )}
                >
                  {st === "active" ? (
                    <span aria-hidden className="absolute inline-flex size-full animate-ping rounded-full bg-primary opacity-40" />
                  ) : null}
                  {st === "done" ? (
                    <Check className="size-2.5" aria-hidden />
                  ) : (
                    <span aria-hidden className="size-1 rounded-full bg-current" />
                  )}
                </span>
                <span
                  className={cn(
                    "mt-1.5 text-center text-xs",
                    st === "active" && "font-medium text-primary",
                    st === "done" && "text-muted-foreground",
                    st === "todo" && "text-faint",
                  )}
                >
                  {stage.label}
                </span>
              </li>
            );
          })}
        </ol>
      </CardContent>
    </Card>
  );
}
