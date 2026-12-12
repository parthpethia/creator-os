export { ApiError, apiRequest, type ApiClientOptions } from "./client";
export { uploadScripts, generateScript, getLatestScript, saveDraftScript, publishScript, rewriteSection, auditScript, getScriptById, updateScript, listScripts } from "./scripts";
export {
  analyzeCreatorDNA,
  getLatestDNA,
  updateCreatorDNA,
  getDNAOverview,
  listDNAPatterns,
  listDNAEvidence,
  listDNAProposals,
  approveDNAProposal,
  dismissDNAProposal,
  runDNALearning,
} from "./dna";
export {
  generateIdeas,
  getLatestIdeas,
  saveIdea,
  createCustomIdea,
  regenerateSimilarIdea,
  recordIdeaFeedback,
  getIdeaEvidence,
  getIdeaAttribution,
} from "./ideas";
export { getVoiceProfile } from "./voice";
export { analyzeAudience, getLatestAudience, updateAudiencePersona } from "./audience";
export * from "./workspace";
export * from "./ingestion";
export * from "./performance";

export * from "./comparisons";
export * from "./trends";
export * from "./trend-matching";
export * from "./opportunity-expansion";
export * from "./types";
export * from "./agents";


