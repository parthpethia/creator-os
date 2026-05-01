from app.repos.creator_profiles_repo import CreatorProfilesRepository
from app.repos.generated_scripts_repo import GeneratedScriptsRepository
from app.repos.ideas_repo import IdeasRepository
from app.repos.scripts_repo import ScriptsRepository
from app.services.ai_service import AIService
from app.services.dna_service import DnaService
from app.services.ideas_service import IdeasService
from app.services.scripts_service import ScriptsService

scripts_repo = ScriptsRepository()
creator_profiles_repo = CreatorProfilesRepository()
ideas_repo = IdeasRepository()
generated_scripts_repo = GeneratedScriptsRepository()
ai_service = AIService()

scripts_service = ScriptsService(
    scripts_repo=scripts_repo,
    creator_profiles_repo=creator_profiles_repo,
    ideas_repo=ideas_repo,
    generated_scripts_repo=generated_scripts_repo,
)
dna_service = DnaService(
    scripts_repo=scripts_repo,
    creator_profiles_repo=creator_profiles_repo,
    ai_service=ai_service,
)
ideas_service = IdeasService(
    creator_profiles_repo=creator_profiles_repo,
    ideas_repo=ideas_repo,
    ai_service=ai_service,
)
