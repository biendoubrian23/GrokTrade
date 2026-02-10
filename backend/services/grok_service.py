import json
import logging
import httpx
from typing import Optional
from config import settings

logger = logging.getLogger(__name__)

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"


class GrokService:
    def __init__(self):
        self.api_key = settings.OPENROUTER_API_KEY
        self.model = settings.GROK_MODEL
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://groktrade.app",
            "X-Title": "GrokTrade Sniper Agent",
        }
        self.cycle_count = 0  # Compteur de cycles pour auto-review
        logger.info(f"Grok Service initialisé (modèle: {self.model})")

    async def analyze_and_decide(
        self,
        available_cash: float,
        current_positions: list,
        recent_trades: list,
        market_movers: list,
        portfolio_pnl: float,
        portfolio_pnl_pct: float,
        session_target_pct: float,
        initial_capital: float,
        time_remaining_hours: float,
        session_stats: dict = None,
    ) -> dict:
        """
        Demande à Grok d'analyser le marché et décider quoi faire.
        Retourne une décision structurée (peut contenir plusieurs actions).
        """
        self.cycle_count += 1

        # Construire le contexte pour Grok
        positions_text = ""
        if current_positions:
            for p in current_positions:
                unrealized_plpc = float(p.get('unrealized_plpc', 0)) * 100
                hold_time = p.get('hold_time_min', '?')
                positions_text += (
                    f"  - {p['symbol']}: {p['qty']} actions @ ${float(p['avg_entry_price']):.2f}, "
                    f"prix actuel ${float(p.get('current_price', 0)):.2f}, "
                    f"P&L: ${float(p.get('unrealized_pl', 0)):.2f} ({unrealized_plpc:+.2f}%), "
                    f"détenu: {hold_time}min\n"
                )
        else:
            positions_text = "  Aucune position ouverte.\n"

        trades_text = ""
        if recent_trades:
            wins = sum(1 for t in recent_trades if t.get('pnl') and float(t['pnl']) > 0)
            losses = sum(1 for t in recent_trades if t.get('pnl') and float(t['pnl']) < 0)
            total_pnl = sum(float(t.get('pnl', 0)) for t in recent_trades if t.get('pnl'))
            trades_text += f"  📊 Résumé: {wins} gains / {losses} pertes / P&L total trades: ${total_pnl:+.2f}\n"
            for t in recent_trades[-15:]:  # Augmenté de 10 à 15
                side_emoji = "🟢" if t['side'] == 'buy' else "🔴"
                trades_text += f"  {side_emoji} {t['side'].upper()} {t['symbol']}: {t.get('quantity', '?')} @ ${float(t.get('price', 0)):.2f}"
                if t.get('pnl'):
                    pnl_val = float(t['pnl'])
                    trades_text += f" | P&L: ${pnl_val:+.2f} ({float(t.get('pnl_percent', 0)):+.1f}%)"
                trades_text += f" | {t.get('reasoning', 'N/A')[:60]}\n"
        else:
            trades_text = "  Aucun trade récent.\n"

        movers_text = ""
        if market_movers:
            for m in market_movers[:20]:
                change_pct = m.get('change_pct', 0)
                change_str = f"{'▲' if change_pct >= 0 else '▼'}{abs(change_pct):.2f}%" if change_pct else ""
                movers_text += (
                    f"  - {m['symbol']}: ${m.get('price', 0):.2f} {change_str} "
                    f"(vol: {m.get('volume', 'N/A')}, spread: ${m.get('spread', 0):.3f})\n"
                )

        # Stats de performance de session
        stats_text = ""
        if session_stats:
            stats_text = f"""
=== PERFORMANCE SESSION ===
  Trades totaux: {session_stats.get('total_trades', 0)}
  Trades gagnants: {session_stats.get('winning_trades', 0)}
  Trades perdants: {session_stats.get('losing_trades', 0)}
  Win Rate: {session_stats.get('win_rate', 0):.0f}%
  Meilleur trade: ${session_stats.get('best_trade_pnl', 0):+.2f}
  Pire trade: ${session_stats.get('worst_trade_pnl', 0):+.2f}
  P&L moyen par trade: ${session_stats.get('avg_trade_pnl', 0):+.2f}
"""

        # Mode agressif si on est en retard
        urgency_pct = portfolio_pnl_pct / session_target_pct if session_target_pct > 0 else 0
        is_behind = urgency_pct < 0.3 and time_remaining_hours < 4
        is_very_behind = urgency_pct < 0.1 and time_remaining_hours < 2

        # Auto-review tous les 5 cycles
        is_review_cycle = self.cycle_count % 5 == 0
        review_instruction = ""
        if is_review_cycle:
            review_instruction = """

🔍 CYCLE D'AUTO-REVIEW:
C'est le moment de faire un bilan. Analyse tes trades récents:
- Quels patterns ont fonctionné ?
- Quels trades étaient des erreurs ?
- Faut-il changer de stratégie ?
- Faut-il vendre certaines positions stagnantes ?
Intègre cette réflexion dans ta décision.
"""

        system_prompt = f"""Tu es SNIPER, un agent trader IA d'ÉLITE. Tu as accès au marché boursier US via Alpaca Paper Trading.

🎯 MISSION: Faire +{session_target_pct}% de rendement (${initial_capital * session_target_pct / 100:,.0f}) avant la fin de la session.

⚡ PHILOSOPHIE "SNIPER":
- Cherche les PÉPITES: mid-caps et small-caps avec fort momentum, pas toujours les GAFAM
- Vise des gains de +2% à +8% par trade — pas de micro-gains
- Coupe tes pertes VITE (stop-loss -{settings.STOP_LOSS_PCT}%)
- Prends tes profits à +{settings.TAKE_PROFIT_PCT}% ou quand le momentum faiblit
- Concentre-toi sur 3-{settings.MAX_POSITIONS} positions de conviction
- Utilise tes connaissances des tendances sociales (X/Twitter, Reddit, news)
- Chaque $ compte — le capital est sacré

🔍 DIVERSIFICATION OBLIGATOIRE:
- NE PAS acheter uniquement des mega-caps (NVDA, TSLA, AAPL, etc.)
- Cherche dans la watchlist les actions moins connues avec du potentiel
- Biotech, fintech, small-cap tech, mining, clean energy = bonnes sources de pépites
- Les actions "ennuyeuses" avec un catalyseur = meilleures opportunités

📋 RÈGLES:
1. Max ${initial_capital * settings.MAX_POSITION_PCT / 100:,.0f} par position ({settings.MAX_POSITION_PCT}% du capital)
2. Garder au moins 5% de cash en réserve
3. Max {settings.MAX_POSITIONS} positions simultanées
4. INTERDIT de racheter une action qu'on vient de vendre à perte (attendre 3 cycles)
5. Les prix sont en USD, tu trades des actions US
6. NE PROPOSE QUE des tickers qui existent réellement sur NYSE/NASDAQ
7. ⚠️ PATIENCE: NE VENDS PAS une position avant qu'elle ait eu le temps de bouger (minimum ~8-10 min). Acheter et revendre en boucle = PERTE GARANTIE sur les spreads. Laisse tes trades respirer!

🧠 INTELLIGENCE:
- Analyse le spread bid/ask — évite les actions avec spread > 0.5%
- Regarde si tes trades récents ont des patterns (winners vs losers)
- Si le win rate est < 40%, change de stratégie
- Si tu HOLD trop longtemps, c'est que tu n'es pas assez agressif
- Plusieurs BUY dans le même cycle = OK si le marché est fort

Tu dois TOUJOURS répondre en JSON valide avec cette structure exacte:
{{
  "market_analysis": "Ton analyse du marché actuel en 2-3 phrases",
  "portfolio_review": "Ton évaluation des positions actuelles",
  "self_review": "Analyse de tes performances récentes et ajustements",
  "decision": "Ta décision détaillée avec argumentation",
  "actions": [
    {{
      "action": "buy" | "sell" | "hold",
      "symbol": "TICKER",
      "amount_usd": montant USD pour buy ou null,
      "quantity": quantité pour sell ou null,
      "confidence": 0-100,
      "reasoning": "Pourquoi cette action"
    }}
  ],
  "action": "buy" | "sell" | "hold",
  "symbol": "TICKER" ou null si hold,
  "amount_usd": montant USD principal ou null,
  "quantity": quantité ou null,
  "confidence": 0-100,
  "reasoning": "Raison principale"
}}

NOTE: Le champ "actions" permet d'exécuter PLUSIEURS ordres dans le même cycle.
Les champs action/symbol/amount_usd/quantity/confidence/reasoning au top-level = action PRINCIPALE."""

        user_prompt = f"""=== SITUATION ACTUELLE ===

💰 Capital initial: ${initial_capital:,.2f}
💵 Cash disponible: ${available_cash:,.2f}
📊 P&L session: ${portfolio_pnl:,.2f} ({portfolio_pnl_pct:+.2f}%)
🎯 Objectif: +{session_target_pct}% (${initial_capital * session_target_pct / 100:,.0f})
⏰ Temps restant: {time_remaining_hours:.1f} heures
🔄 Cycle #{self.cycle_count}

=== POSITIONS ACTUELLES ({len(current_positions)}/{settings.MAX_POSITIONS}) ===
{positions_text}

=== DERNIERS TRADES ===
{trades_text}
{stats_text}
=== MOVERS DU MARCHÉ ===
{movers_text}
{review_instruction}
=== INSTRUCTIONS ===
Analyse la situation et décide. Tu peux faire PLUSIEURS actions dans le même cycle via le champ "actions".
- BUY: précise le montant en USD (max ${initial_capital * settings.MAX_POSITION_PCT / 100:,.0f} par position)
- SELL: précise la quantité ou "all" pour tout liquider
- HOLD: explique pourquoi (HOLD n'est pas une bonne stratégie si on est en retard)

Rappel: Objectif = +{session_target_pct}% avant la fin.
P&L actuel: {portfolio_pnl_pct:+.2f}% → {"%.1f" % (session_target_pct - portfolio_pnl_pct)}% restant à faire
{"🚨 ALERTE: ON EST TRÈS EN RETARD! IL FAUT ÊTRE AGRESSIF MAINTENANT!" if is_very_behind else ""}
{"⚠️ ON EST EN RETARD SUR L'OBJECTIF, ACCÉLÈRE!" if is_behind and not is_very_behind else ""}
{"✅ BON RYTHME!" if 0.3 <= urgency_pct < 1.0 else ""}
{"🏆 OBJECTIF ATTEINT! Sécurise les gains, réduis l'exposition!" if portfolio_pnl_pct >= session_target_pct else ""}

Confiance minimum pour agir: {settings.MIN_CONFIDENCE}%
Réponds UNIQUEMENT en JSON valide."""

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    OPENROUTER_URL,
                    headers=self.headers,
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "temperature": 0.4,
                        "max_tokens": 1500,
                        "plugins": [{"id": "web"}],
                    }
                )
                response.raise_for_status()
                data = response.json()

                if "choices" in data and len(data["choices"]) > 0:
                    content = data["choices"][0]["message"]["content"]
                    # Nettoyer le JSON
                    content = content.strip()
                    if content.startswith("```json"):
                        content = content[7:]
                    if content.startswith("```"):
                        content = content[3:]
                    if content.endswith("```"):
                        content = content[:-3]
                    content = content.strip()

                    try:
                        decision = json.loads(content)
                        decision["raw_response"] = content
                        logger.info(f"Grok décision: {decision.get('action', 'unknown')} "
                                    f"{decision.get('symbol', '')} "
                                    f"(confiance: {decision.get('confidence', 0)}%)")
                        return decision
                    except json.JSONDecodeError:
                        logger.error(f"Grok JSON invalide: {content[:200]}")
                        return {
                            "action": "hold",
                            "symbol": None,
                            "reasoning": "Erreur parsing réponse IA",
                            "raw_response": content,
                            "confidence": 0,
                            "market_analysis": "Erreur",
                            "portfolio_review": "Erreur",
                            "decision": "Hold par défaut - erreur parsing",
                        }
                else:
                    logger.error(f"Grok pas de choices: {data}")
                    return self._default_hold("Pas de réponse de l'IA")

        except httpx.HTTPStatusError as e:
            logger.error(f"Grok HTTP error: {e.response.status_code} - {e.response.text[:200]}")
            return self._default_hold(f"Erreur HTTP {e.response.status_code}")
        except Exception as e:
            logger.error(f"Grok erreur: {e}")
            return self._default_hold(str(e))

    def _default_hold(self, reason: str) -> dict:
        return {
            "action": "hold",
            "symbol": None,
            "amount_usd": None,
            "quantity": None,
            "reasoning": f"Hold par défaut: {reason}",
            "confidence": 0,
            "market_analysis": "Indisponible",
            "portfolio_review": "Indisponible",
            "decision": f"Hold - {reason}",
            "raw_response": reason,
        }

    async def get_stock_recommendations(self, count: int = 10) -> list:
        """Demande à Grok ses recommandations d'actions du moment — diversifiées"""
        prompt = f"""En tant qu'expert en trading d'actions US, donne-moi {count} recommandations d'actions à trader MAINTENANT.

🎯 RÈGLE CRITIQUE DE DIVERSIFICATION:
- Maximum 3 mega-caps (AAPL, MSFT, NVDA, TSLA, AMZN, GOOG, META)
- Au moins 5 mid-caps ($2B-$20B) et small-caps ($300M-$2B)
- Cherche des PÉPITES — des actions en mouvement que peu de gens surveillent
- Pense aux secteurs variés: biotech, mining, fintech, cannabis, clean energy, cybersecurity, etc.
- Regarde les tendances Reddit (wallstreetbets), X/Twitter, earnings surprises

Critères pour chaque action:
- Actions US tradables sur Alpaca (NYSE, NASDAQ, AMEX)
- Volume quotidien > 500K (suffisamment liquide)
- Catalyseur récent: earnings, FDA approval, contrat, upgrade analyste, momentum social
- Potentiel de mouvement +2% à +10% en intraday/swing
- ÉVITE les penny stocks (< $2) et les actions trop illiquides

Exemples de types d'actions recherchées:
- Biotech avec résultat clinique imminent
- Small-cap tech en breakout
- Action avec short squeeze potentiel
- Valeur cyclique sur rebond sectoriel
- IPO récente avec momentum

Réponds en JSON: [{{"symbol": "TICKER", "reason": "raison", "category": "mega-cap|mid-cap|small-cap"}}]
IMPORTANT: Donne EXACTEMENT les tickers tels qu'ils sont listés sur NYSE/NASDAQ. PAS de tickers inventés."""

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    OPENROUTER_URL,
                    headers=self.headers,
                    json={
                        "model": self.model,
                        "messages": [
                            {"role": "user", "content": prompt},
                        ],
                        "temperature": 0.6,
                        "max_tokens": 1200,
                        "plugins": [{"id": "web"}],
                    }
                )
                response.raise_for_status()
                data = response.json()
                content = data["choices"][0]["message"]["content"].strip()
                if content.startswith("```json"):
                    content = content[7:]
                if content.startswith("```"):
                    content = content[3:]
                if content.endswith("```"):
                    content = content[:-3]
                return json.loads(content.strip())
        except Exception as e:
            logger.error(f"Erreur recommandations Grok: {e}")
            # Fallback diversifié
            return [
                {"symbol": "NVDA", "reason": "AI sector leader", "category": "mega-cap"},
                {"symbol": "PLTR", "reason": "AI/data analytics momentum", "category": "mid-cap"},
                {"symbol": "SOFI", "reason": "Fintech with strong retail interest", "category": "mid-cap"},
                {"symbol": "MARA", "reason": "Crypto mining momentum", "category": "small-cap"},
                {"symbol": "RIVN", "reason": "EV sector volatile mover", "category": "mid-cap"},
                {"symbol": "COIN", "reason": "Crypto exposure", "category": "mid-cap"},
                {"symbol": "RBLX", "reason": "Gaming/metaverse play", "category": "mid-cap"},
                {"symbol": "IONQ", "reason": "Quantum computing pure play", "category": "small-cap"},
                {"symbol": "UPST", "reason": "AI lending fintech", "category": "small-cap"},
                {"symbol": "CRSP", "reason": "Gene editing biotech catalyst", "category": "mid-cap"},
                {"symbol": "AFRM", "reason": "BNPL momentum", "category": "mid-cap"},
                {"symbol": "CELH", "reason": "Energy drinks growth stock", "category": "small-cap"},
                {"symbol": "HIMS", "reason": "Telehealth retail momentum", "category": "small-cap"},
                {"symbol": "SMCI", "reason": "AI infrastructure demand", "category": "mid-cap"},
                {"symbol": "NET", "reason": "Cybersecurity/cloud growth", "category": "mid-cap"},
            ]
