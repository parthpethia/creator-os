import type { IdeaFormat, IdeaGoal } from "../ideas/idea-types";

export type ScriptIdeaContext = {
  id: string;
  topicTitle: string;
  hookAngle: string;
  whyFitsDna: string;
  format: IdeaFormat;
  goal: IdeaGoal;
};

export type ScriptSections = {
  heading: string;
  items: string[];
};
