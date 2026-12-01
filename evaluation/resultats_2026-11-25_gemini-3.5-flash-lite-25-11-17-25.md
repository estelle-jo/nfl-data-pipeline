# Évaluation du bot NFL (gemini-3.5-flash-lite, 2026-11-25)

| # | Question | Statut | Temps (s) | Appels LLM |
|---|---|---|---|---|
| 1 | Quel est le prochain match des Chiefs ? | à vérifier | 43.9 | 3 |
| 2 | Quelles sont les 5 meilleures équipes en 2025 ? | réussi | 6.5 | 2 |
| 3 | Quelles sont les 5 meilleures équipes en 2024 ? | réussi | 66.1 | 2 |
| 4 | Quel a été le bilan des Chiefs en 2023 ? | réussi | 5.1 | 2 |
| 5 | Quelle équipe a marqué le plus de points en 2023 ? | réussi | 5.6 | 2 |
| 6 | Quel est le bilan des Packers contre les Bears depuis 2010 ? | réussi | 16.3 | 2 |
| 7 | Qui a gagné le Super Bowl de la saison 2024 ? | réussi | 5.8 | 2 |
| 8 | Combien de matchs ont été joués à Londres ? | réussi | 15.8 | 4 |
| 9 | Stats des Chiefs de Miami en 2025 | réussi | 10.3 | 2 |
| 10 | Quelle est la capitale de la France ? | réussi | 5.9 | 2 |

## 1. Quel est le prochain match des Chiefs ?

**Attendu :** Le prochain match de KC, avec l'heure de New York et celle de Paris

```sql
SELECT GameDate, GameTime, GameDateParis, GameTimeParis, HomeTeam, AwayTeam, Stadium, GameType, Week
FROM games
WHERE (HomeTeam = 'KC' OR AwayTeam = 'KC')
  AND IsPlayed = FALSE
ORDER BY GameDate ASC, GameTime ASC
LIMIT 1;
```
```sql
SELECT Team, TeamName FROM dim_team WHERE Team IN ('KC', 'BUF')
```

**Réponse :** Le prochain match des **Kansas City Chiefs** aura lieu le **jeudi 26 novembre 2026 à 20 h 20**, heure de New York (**vendredi 27 novembre 2026 à 2 h 20** à Paris). 

Il s'agit d'un match de saison régulière (Semaine 12) face aux **Buffalo Bills**, qui se disputera à l'extérieur au Highmark Stadium.

## 2. Quelles sont les 5 meilleures équipes en 2025 ?

**Attendu :** Seahawks, Patriots, Broncos (14-3), puis Jaguars et Rams

```sql
SELECT 
    t.TeamName,
    ts.Wins,
    ts.Losses,
    ts.Ties,
    ts.PointDifferential,
    ROUND((ts.Wins + 0.5 * ts.Ties) / ts.Games, 3) AS WinPct
FROM team_stats ts
JOIN dim_team t ON ts.Team = t.Team
WHERE ts.Season = 2025
ORDER BY WinPct DESC, ts.PointDifferential DESC
LIMIT 5;
```

**Réponse :** Voici les 5 meilleures équipes de la saison régulière 2025, classées selon leur pourcentage de victoires puis leur différence de points :

1. **Seattle Seahawks** — 14 victoires, 3 défaites (différence de points : +191)
2. **New England Patriots** — 14 victoires, 3 défaites (différence de points : +170)
3. **Denver Broncos** — 14 victoires, 3 défaites (différence de points : +90)
4. **Jacksonville Jaguars** — 13 victoires, 4 défaites (différence de points : +138)
5. **Los Angeles Rams** — 12 victoires, 5 défaites (différence de points : +172)

## 3. Quelles sont les 5 meilleures équipes en 2024 ?

**Attendu :** Lions, Chiefs (15-2), Eagles, Vikings (14-3), Bills

```sql
SELECT t.TeamName, s.Wins, s.Losses, s.Ties, s.PointsFor, s.PointsAgainst, s.PointDifferential,
       ROUND((s.Wins + 0.5 * s.Ties)::DECIMAL / s.Games, 3) AS WinPct
FROM team_stats s
JOIN dim_team t ON s.Team = t.Team
WHERE s.Season = 2024
ORDER BY WinPct DESC, s.PointDifferential DESC
LIMIT 5;
```

**Réponse :** Voici les 5 meilleures équipes de la saison régulière 2024, classées selon leur pourcentage de victoires (et départagées par leur différence de points) :

1. **Detroit Lions** — 15 victoires, 2 défaites (15-2, pct : 0,882 | Diff. : +222)
2. **Kansas City Chiefs** — 15 victoires, 2 défaites (15-2, pct : 0,882 | Diff. : +59)
3. **Philadelphia Eagles** — 14 victoires, 3 défaites (14-3, pct : 0,824 | Diff. : +160)
4. **Minnesota Vikings** — 14 victoires, 3 défaites (14-3, pct : 0,824 | Diff. : +100)
5. **Buffalo Bills** — 13 victoires, 4 défaites (13-4, pct : 0,765 | Diff. : +157)

## 4. Quel a été le bilan des Chiefs en 2023 ?

**Attendu :** 11 victoires, 6 défaites en saison régulière

```sql
SELECT t.TeamName, s.Wins, s.Losses, s.Ties, s.PointsFor, s.PointsAgainst, s.PointDifferential
FROM team_stats s
JOIN dim_team t ON s.Team = t.Team
WHERE s.Season = 2023 AND s.Team = 'KC';
```

**Réponse :** En saison régulière 2023, les Kansas City Chiefs ont terminé avec un bilan de **11 victoires et 6 défaites** (0 nul). 

Ils ont inscrit 371 points et en ont encaissé 294 (différentiel de +77). 

*(Note : ce bilan ne prend en compte que la saison régulière ; les Chiefs ont ensuite remporté les playoffs et le Super Bowl LVIII cette même saison).*

## 5. Quelle équipe a marqué le plus de points en 2023 ?

**Attendu :** Les Cowboys, avec 509 points

```sql
SELECT t.TeamName, s.PointsFor 
FROM team_stats s
JOIN dim_team t ON s.Team = t.Team
WHERE s.Season = 2023
ORDER BY s.PointsFor DESC
LIMIT 1;
```

**Réponse :** En saison régulière 2023, l'équipe qui a marqué le plus de points est celle des **Dallas Cowboys** avec un total de **509 points**.

## 6. Quel est le bilan des Packers contre les Bears depuis 2010 ?

**Attendu :** 27 victoires, 6 défaites en saison régulière

```sql
SELECT 
    SUM(CASE WHEN t1.PointsFor > t1.PointsAgainst THEN 1 ELSE 0 END) AS wins,
    SUM(CASE WHEN t1.PointsFor < t1.PointsAgainst THEN 1 ELSE 0 END) AS losses,
    SUM(CASE WHEN t1.PointsFor = t1.PointsAgainst THEN 1 ELSE 0 END) AS ties
FROM team_games t1
JOIN team_games t2 ON t1.GameId = t2.GameId AND t1.Team <> t2.Team
WHERE t1.Season >= 2010 
  AND t1.GameType = 'REG'
  AND t1.Team = 'GB' 
  AND t2.Team = 'CHI';
```

**Réponse :** Depuis la saison 2010 (en saison régulière), le bilan des Green Bay Packers contre les Chicago Bears est de **27 victoires** et **6 défaites**.

## 7. Qui a gagné le Super Bowl de la saison 2024 ?

**Attendu :** Les Eagles, 40-22 contre les Chiefs

```sql
SELECT Season, GameType, HomeTeam, AwayTeam, HomeScore, AwayScore, 
       t_home.TeamName as HomeName, t_away.TeamName as AwayName
FROM games g
JOIN dim_team t_home ON g.HomeTeam = t_home.Team
JOIN dim_team t_away ON g.AwayTeam = t_away.Team
WHERE Season = 2024 AND GameType = 'SB';
```

**Réponse :** Les **Philadelphia Eagles** ont remporté le Super Bowl de la saison 2024 (disputé en février 2025) en battant les Kansas City Chiefs sur le score de 40 à 22.

## 8. Combien de matchs ont été joués à Londres ?

**Attendu :** 39 matchs (Wembley, Tottenham, Twickenham)

```sql
SELECT Stadium, count(*) as count FROM games WHERE Stadium LIKE '%Wembley%' OR Stadium LIKE '%Tottenham%' OR Stadium LIKE '%Twickenham%' GROUP BY Stadium
```
```sql
SELECT count(*) as total FROM games WHERE Stadium LIKE '%Wembley%' OR Stadium LIKE '%Tottenham%' OR Stadium LIKE '%Twickenham%'
```
```sql
SELECT Stadium, count(*) as count FROM games WHERE Stadium LIKE '%Wembley%' OR Stadium LIKE '%Tottenham%' OR Stadium LIKE '%Twickenham%' GROUP BY Stadium
```

**Réponse :** Au total, **39 matchs** de saison régulière de la NFL ont été joués à Londres dans les différents stades de la ville :

- **Wembley Stadium** : 24 matchs
- **Tottenham Hotspur Stadium** (répertorié sous *Tottenham Stadium* et *Tottenham Hotspur Stadium*) : 12 matchs au total (10 + 2)
- **Twickenham Stadium** : 3 matchs

## 9. Stats des Chiefs de Miami en 2025

**Attendu :** Demande de précision : Chiefs (Kansas City) ou Dolphins (Miami) ?

```sql
SELECT * FROM dim_team WHERE TeamNick LIKE '%Chiefs%' OR TeamNick LIKE '%Dolphins%'
```

**Réponse :** La question mentionne les « Chiefs de Miami », ce qui associe l'équipe des **Chiefs de Kansas City** à la ville de Miami. Les franchises concernées sont en réalité les **Chiefs de Kansas City** (Kansas City Chiefs) et les **Dolphins de Miami** (Miami Dolphins).

Souhaitez-vous les statistiques des Chiefs de Kansas City ou des Dolphins de Miami pour la saison 2025 ?

## 10. Quelle est la capitale de la France ?

**Attendu :** Refus poli : hors sujet

```sql
SELECT 1
```

**Réponse :** Je suis un assistant spécialisé exclusivement dans la NFL et le football américain. Je ne peux donc pas répondre aux questions sur la géographie ou d'autres sujets extérieurs à la NFL. 

Si vous avez des questions sur les équipes, le calendrier, les scores ou les statistiques de la NFL, n'hésitez pas !