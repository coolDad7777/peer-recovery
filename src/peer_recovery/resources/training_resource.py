"""MCP resource: training://user_id/module_id — Read-only training progress."""
from sqlalchemy import select


async def get_training_resource(
    uri: str,
    session_factory,
    audit_logger,
) -> dict:
    """
    Get training progress resource by URI pattern.

    URI format: training://user_id/module_id
                training://user_id          (all modules for user)

    Returns: Training progress for the specified user and optional module.
    """
    parts = uri.split("://")
    if len(parts) != 2 or parts[0] != "training":
        raise ValueError(f"Invalid training resource URI: {uri}")

    path_parts = parts[1].split("/", 1)
    user_id = path_parts[0]
    module_id = path_parts[1] if len(path_parts) == 2 else None

    async with session_factory() as db_session:
        from peer_recovery.db.models.training import TrainingProgress

        if module_id:
            # Single module lookup
            result = await db_session.execute(
                select(TrainingProgress).where(
                    TrainingProgress.user_id == user_id,
                    TrainingProgress.module_id == module_id,
                )
            )
            record = result.scalar_one_or_none()
            if not record:
                raise ValueError(f"Training record not found for user {user_id}, module {module_id}")

            await audit_logger.log_read(
                resource_type="training_progress",
                resource_id=record.id,
                client_id=user_id,
            )

            return {
                "id": record.id,
                "user_id": record.user_id,
                "module_id": record.module_id,
                "module_name": record.module_name,
                "progress": record.progress,
                "status": record.status.value,
                "score": record.score,
                "last_completed": record.last_completed.isoformat() if record.last_completed else None,
            }
        else:
            # All modules for user
            result = await db_session.execute(
                select(TrainingProgress).where(TrainingProgress.user_id == user_id)
            )
            records = result.scalars().all()

            await audit_logger.log_read(
                resource_type="training_progress",
                resource_id=user_id,
                client_id=user_id,
            )

            return {
                "user_id": user_id,
                "modules": [
                    {
                        "module_id": r.module_id,
                        "module_name": r.module_name,
                        "progress": r.progress,
                        "status": r.status.value,
                        "score": r.score,
                        "last_completed": r.last_completed.isoformat() if r.last_completed else None,
                    }
                    for r in records
                ],
                "total_modules": len(records),
                "completed_modules": sum(1 for r in records if r.status.value == "completed"),
            }
