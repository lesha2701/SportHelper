-- Clarify the agreed first contest prize without replacing customised awards or final results.
UPDATE contest_prizes p
SET title='Билеты на игру МБА (Москва)',
    description=CASE WHEN p.description='Для победителей из всех регионов. Формат и детали получения согласуем с командой платформы.'
        THEN 'Билеты на игру московской команды МБА. Дату матча и детали получения согласуем с победителем. Для участников из всех регионов.'
        ELSE p.description END
FROM contests c
WHERE p.contest_id=c.id AND c.month='2026-12-01' AND p.place=2
  AND p.title='Билеты на игру' AND c.finalized_at IS NULL;
