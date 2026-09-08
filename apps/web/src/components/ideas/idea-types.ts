export type IdeaFormat = "Short-form" | "Long-form" | "Carousel" | "Thread";
export type IdeaCategory = "Viral" | "Evergreen" | "Authority" | "Community";
export type IdeaGoal = "Growth" | "Authority" | "Engagement";

export type IdeaScoreBreakdown = {
  creator_fit: number;
  audience_fit: number;
  trend_momentum: number;
  originality: number;
  execution_difficulty: number;
  overall_opportunity: number;
};

export type IdeaItem = {
  id: string;
  topicTitle: string;
  hookAngle: string;
  whyFitsDna: string;
  format: IdeaFormat;
  category: IdeaCategory;
  goal: IdeaGoal;
  strategicValue: number;
  isSaved?: boolean;
  scores?: IdeaScoreBreakdown;
  whyThisCreator?: string | null;
  whyNow?: string | null;
  supportingEvidence?: Array<Record<string, any>>;
  evidenceStrength?: number;
  creatorFitScore?: number;
  outcomeStatus?: string;
};

