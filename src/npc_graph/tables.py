"""Lookup tables from Bicalho-Feijó-Baffa (2020) + the LangGraph extension.

Emotion vector order:
0: Fear(+) / Anger(-)
1: Joy(+) / Sadness(-)
2: Surprise(+) / Anticipation(-)
3: Trust(+) / Disgust(-)
"""

EMOTION_VECTORS: dict[str, list[float]] = {
    # Primary & intensity levels (Tables I & II)
    "Serenity": [0, 0.2, 0, 0],
    "Joy": [0, 0.5, 0, 0],
    "Ecstasy": [0, 1.0, 0, 0],
    "Acceptance": [0, 0, 0, 0.2],
    "Trust": [0, 0, 0, 0.5],
    "Admiration": [0, 0, 0, 1.0],
    "Apprehension": [0.2, 0, 0, 0],
    "Fear": [0.5, 0, 0, 0],
    "Terror": [1.0, 0, 0, 0],
    "Distraction": [0, 0, 0.2, 0],
    "Surprise": [0, 0, 0.5, 0],
    "Amazement": [0, 0, 1.0, 0],
    "Pensiveness": [0, -0.2, 0, 0],
    "Sadness": [0, -0.5, 0, 0],
    "Grief": [0, -1.0, 0, 0],
    "Boredom": [0, 0, 0, -0.2],
    "Disgust": [0, 0, 0, -0.5],
    "Loathing": [0, 0, 0, -1.0],
    "Annoyance": [-0.2, 0, 0, 0],
    "Anger": [-0.5, 0, 0, 0],
    "Rage": [-1.0, 0, 0, 0],
    "Interest": [0, 0, -0.2, 0],
    "Anticipation": [0, 0, -0.5, 0],
    "Vigilance": [0, 0, -1.0, 0],
    # Dyads from Table V & IX
    "Love": [0, 0.5, 0, 0.5],
    "Submission": [0.5, 0, 0, 0.5],
    "Awe": [0.5, 0, 0.5, 0],
    "Disapproval": [0, -0.5, 0.5, 0],
    "Remorse": [0, -0.5, 0, -0.5],
    "Contempt": [-0.5, 0, 0, -0.5],
    "Aggressiveness": [-0.5, 0, -0.5, 0],
    "Optimism": [0, 0.5, -0.5, 0],
    "Outrage": [-0.5, 0, 0.5, 0],
    "Despair": [0.5, -0.5, 0, 0],
    "Pessimism": [0, -0.5, -0.5, 0],
    "Unbelief": [0, 0, 0.5, -0.5],
    "Pride": [-0.5, 0.5, 0, 0],
    "Hope": [0, 0, -0.5, 0.5],
    "Shame": [0.5, 0, 0, -0.5],
    "Sentimentality": [0, -0.5, 0, 0.5],
    "Dominance": [-0.5, 0, 0, 0.5],
    "Anxiety": [0.5, 0, -0.5, 0],
    "Delight": [0, 0.5, 0.5, 0],
    "Cynicism": [0, 0, -0.5, -0.5],
    "Curiosity": [0, 0, 0.5, 0.5],
    "Envy": [-0.5, -0.5, 0, 0],
    "Guilt": [0.5, 0.5, 0, 0],
    "Morbidness": [0, 0.5, 0, -0.5],
}

# Table IX: available mental states & related emotions.
EMOTION_TO_MENTAL_STATE: dict[str, str] = {
    "Rage": "Anger",
    "Anger": "Anger",
    "Annoyance": "Anger",
    "Outrage": "Anger",
    "Envy": "Anger",
    "Aggressiveness": "Anger",
    "Dominance": "Anger",
    "Apprehension": "Fear",
    "Fear": "Fear",
    "Terror": "Fear",
    "Guilt": "Fear",
    "Awe": "Fear",
    "Despair": "Fear",
    "Acceptance": "Trust",
    "Trust": "Trust",
    "Admiration": "Trust",
    "Hope": "Trust",
    "Submission": "Trust",
    "Loathing": "Disgust",
    "Disgust": "Disgust",
    "Boredom": "Disgust",
    "Unbelief": "Disgust",
    "Contempt": "Disgust",
    "Shame": "Disgust",
    "Serenity": "Joy",
    "Joy": "Joy",
    "Ecstasy": "Joy",
    "Optimism": "Joy",
    "Love": "Joy",
    "Sentimentality": "Joy",
    "Morbidness": "Joy",
    "Pride": "Joy",
    "Grief": "Sadness",
    "Sadness": "Sadness",
    "Pensiveness": "Sadness",
    "Disapproval": "Sadness",
    "Remorse": "Sadness",
    "Pessimism": "Sadness",
    "Distraction": "Surprise",
    "Surprise": "Surprise",
    "Amazement": "Surprise",
    "Delight": "Surprise",
    "Curiosity": "Surprise",
    "Vigilance": "Anticipation",
    "Anticipation": "Anticipation",
    "Interest": "Anticipation",
    "Anxiety": "Anticipation",
    "Cynicism": "Anticipation",
    "Neutral": "Neutral",
}

# Table X: mental states & trust level factors.
MENTAL_STATE_FACTOR: dict[str, int] = {
    "Anger": -1,
    "Fear": -1,
    "Trust": 1,
    "Disgust": -1,
    "Joy": 1,
    "Sadness": -1,
    "Surprise": 1,
    "Anticipation": -1,
    "Neutral": 0,
}

# Tables VII & VIII: OCEAN factors [O, C, E, A, N].
OCEAN_POS_FACTORS: list[list[int]] = [
    [-1, 1, -1, 1],  # O -> [Fear, Joy, Surprise, Trust]
    [0, 0, 0, 0],  # C
    [0, 1, 1, 1],  # E
    [0, 1, 1, 1],  # A
    [1, -1, 1, -1],  # N
]
OCEAN_NEG_FACTORS: list[list[int]] = [
    [0, -1, -1, -1],  # O -> [Anger, Sadness, Anticipation, Disgust]
    [-1, 1, 1, 0],  # C
    [0, 1, -1, 0],  # E
    [0, 0, -1, -1],  # A
    [1, 1, 1, 1],  # N
]

AXIS_NAMES: list[dict[str, str]] = [
    {
        "0.2": "Apprehension",
        "0.5": "Fear",
        "1": "Terror",
        "-0.2": "Annoyance",
        "-0.5": "Anger",
        "-1": "Rage",
    },
    {
        "0.2": "Serenity",
        "0.5": "Joy",
        "1": "Ecstasy",
        "-0.2": "Pensiveness",
        "-0.5": "Sadness",
        "-1": "Grief",
    },
    {
        "0.2": "Distraction",
        "0.5": "Surprise",
        "1": "Amazement",
        "-0.2": "Interest",
        "-0.5": "Anticipation",
        "-1": "Vigilance",
    },
    {
        "0.2": "Acceptance",
        "0.5": "Trust",
        "1": "Admiration",
        "-0.2": "Boredom",
        "-0.5": "Disgust",
        "-1": "Loathing",
    },
]

ACTION_SPECS: dict[str, dict] = {
    # Table V/VI names kept recognizable. Paper uses "is X"; our action_key is snake_case.
    "polite_talk": {
        "label": "Falar Polidamente",
        "paperAction": "is talking politely",
        "cdKey": "politeness",
        "cdLabel": "Polidez",
        "emotions": ["Boredom", "Envy", "Pride", "Serenity"],
    },
    "impolite_talk": {
        "label": "Falar Sem Polidez",
        "paperAction": "is not talking politely",
        "cdKey": "politeness",
        "cdLabel": "Polidez",
        "emotions": ["Pensiveness", "Guilt", "Morbidness", "Acceptance"],
    },
    "give_item": {
        "label": "Dar Item",
        "paperAction": "is giving item",
        "cdKey": "wealth",
        "cdLabel": "Riqueza",
        "emotions": ["Joy", "Optimism", "Hope", "Trust"],
    },
    "useless_gift": {
        "label": "Dar Item Inútil",
        "paperAction": "is giving item",
        "cdKey": "wealth",
        "cdLabel": "Riqueza",
        "emotions": ["Joy", "Optimism", "Hope", "Trust"],
        "wealthySnubEmotions": ["Boredom", "Disapproval", "Contempt", "Disgust"],
    },
    "give_money": {
        "label": "Dar Dinheiro/Presente Valioso",
        "paperAction": "is giving money",
        "cdKey": "wealth",
        "cdLabel": "Riqueza",
        "emotions": ["Admiration", "Love", "Sentimentality", "Ecstasy"],
    },
    "valuable_gift": {
        "label": "Dar Presente Valioso",
        "paperAction": "is giving money",
        "cdKey": "wealth",
        "cdLabel": "Riqueza",
        "emotions": ["Admiration", "Love", "Sentimentality", "Ecstasy"],
    },
    "steal_item": {
        "label": "Roubar Item",
        "paperAction": "is stealing item",
        "cdKey": "wealth",
        "cdLabel": "Riqueza",
        "emotions": ["Sadness", "Shame", "Remorse", "Disgust"],
    },
    "steal": {
        "label": "Roubar",
        "paperAction": "is stealing item",
        "cdKey": "wealth",
        "cdLabel": "Riqueza",
        "emotions": ["Sadness", "Shame", "Remorse", "Disgust"],
    },
    "steal_money": {
        "label": "Roubar Dinheiro",
        "paperAction": "is stealing money",
        "cdKey": "wealth",
        "cdLabel": "Riqueza",
        "emotions": ["Grief", "Dominance", "Awe", "Loathing"],
    },
    "threaten": {
        "label": "Ameaçar / Atacar",
        "paperAction": "is attacking",
        "cdKey": "dignity",
        "cdLabel": "Dignidade",
        "emotions": ["Rage", "Outrage", "Despair", "Terror"],
    },
    "shoot": {
        "label": "Atirar",
        "paperAction": "is shooting",
        "cdKey": "collectivism",
        "cdLabel": "Coletivismo",
        "emotions": ["Rage", "Outrage", "Despair", "Terror"],
    },
    "harm": {
        "label": "Ferir / Causar Dano",
        "paperAction": "is harming",
        "cdKey": "collectivism",
        "cdLabel": "Coletivismo",
        "emotions": ["Anger", "Contempt", "Pride", "Joy"],
    },
    "injured": {
        "label": "NPC Ferido",
        "paperAction": "is injured",
        "cdKey": "trust",
        "cdLabel": "Confiança",
        "emotions": ["Anger", "Disapproval", "Pride", "Joy"],
    },
    "proxemic_touch": {
        "label": "Invasão Proxêmica / Toque",
        "paperAction": "is intimate",
        "cdKey": "dignity",
        "cdLabel": "Dignidade",
        "emotions": ["Vigilance", "Aggressiveness", "Submission", "Amazement"],
    },
    "zone_social": {
        "label": "Entrada em Zona Social",
        "paperAction": "is social",
        "cdKey": "dignity",
        "cdLabel": "Dignidade",
        "emotions": ["Distraction", "Anxiety", "Delight", "Interest"],
    },
    "zone_personal": {
        "label": "Entrada em Zona Pessoal",
        "paperAction": "is personal",
        "cdKey": "dignity",
        "cdLabel": "Dignidade",
        "emotions": ["Anticipation", "Cynicism", "Curiosity", "Surprise"],
    },
    "zone_intimate": {
        "label": "Entrada em Zona Íntima",
        "paperAction": "is intimate",
        "cdKey": "dignity",
        "cdLabel": "Dignidade",
        "emotions": ["Vigilance", "Aggressiveness", "Submission", "Amazement"],
    },
}

RACE_PRESETS: dict[str, dict] = {
    "Humanos": {
        "culture": {
            "time": 0.70,
            "wealth": 0.75,
            "dignity": 0.25,
            "politeness": 0.80,
            "collectivism": 0.65,
            "rationality": 0.25,
        },
        "ocean": {"O": 0.65, "C": 0.60, "E": 0.70, "A": 0.75, "N": 0.35},
        "pLvl": 0.14,
        "tLvl": 0.55,
    },
    "Roligats": {
        "culture": {
            "time": 0.85,
            "wealth": 0.85,
            "dignity": 0.85,
            "politeness": 0.15,
            "collectivism": 0.70,
            "rationality": 0.25,
        },
        "ocean": {"O": 0.35, "C": 0.55, "E": 0.50, "A": 0.25, "N": 0.85},
        "pLvl": 0.24,
        "tLvl": 0.35,
    },
    "Atropolitanos": {
        "culture": {
            "time": 0.45,
            "wealth": 0.40,
            "dignity": 0.50,
            "politeness": 0.65,
            "collectivism": 0.90,
            "rationality": 0.60,
        },
        "ocean": {"O": 0.75, "C": 0.70, "E": 0.55, "A": 0.70, "N": 0.30},
        "pLvl": 0.18,
        "tLvl": 0.50,
    },
    "Magmorfos": {
        "culture": {
            "time": 0.55,
            "wealth": 0.50,
            "dignity": 0.60,
            "politeness": 0.50,
            "collectivism": 0.50,
            "rationality": 0.50,
        },
        "ocean": {"O": 0.50, "C": 0.50, "E": 0.50, "A": 0.50, "N": 0.50},
        "pLvl": 0.20,
        "tLvl": 0.45,
    },
}
