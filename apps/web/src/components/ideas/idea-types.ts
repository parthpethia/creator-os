export type IdeaFormat = "Short-form" | "Long-form" | "Carousel" | "Thread";
export type IdeaCategory = "Viral" | "Evergreen" | "Authority" | "Community";
export type IdeaGoal = "Growth" | "Authority" | "Engagement";

export type IdeaItem = {
  id: string;
  topicTitle: string;
  hookAngle: string;
  whyFitsDna: string;
  format: IdeaFormat;
  category: IdeaCategory;
  goal: IdeaGoal;
  strategicValue: number;
};
