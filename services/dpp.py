# IMPORTS ==========
import pandas as pd
import json
from pathlib import Path
import heapq


# CONSTANTS ==========
BASE_DIR = Path(__file__).resolve().parent.parent


# FILE READ FUNCTIONS ==========
def read_json_to_df(path: str) -> pd.DataFrame:
    with open(path, "r") as f:
        data = json.load(f)
        data_df = pd.json_normalize(data, sep="_")
        return data_df

def read_json_to_dict(path: str) -> dict:
    with open(path, "r") as f:
        data = json.load(f)
        return data

def read_agents_data_from_json() -> dict:
    agents_json_path = BASE_DIR / "resources" / "agents.json"
    with open(agents_json_path, "r") as f:
        agents_dict = json.load(f)
        return agents_dict

def read_map_df(map: str) -> pd.DataFrame:
    path = BASE_DIR / "resources" / (map + ".json")
    return read_json_to_df(path)


# DATA PROCESSING FUNCTIONS ==========
def get_agents_list() -> list:
    agents_dict = read_agents_data_from_json()
    return list(agents_dict.keys())

def get_agent_block_name(agent) -> str:
    data = read_agents_data_from_json()
    return data[agent]["block_name"]

def get_agent_class(agent) -> str:
    data = read_agents_data_from_json()
    return data[agent]["class"]

def get_agent_archetypes(agent) -> list:
    data = read_agents_data_from_json()
    return data[agent]["archetype"]

def get_map_pickrates(map: str) -> dict:
    # Read the usage file once and return {agent: pickrate} for the map
    df = read_json_to_df(BASE_DIR / "resources" / "agent_usage_pct.json")
    agents = get_agents_list()
    pickrates = {}
    for agent in agents:
        agent_col = map + "_" + agent
        pickrates[agent] = float(df[agent_col].iloc[0]) if agent_col in df.columns and not df.empty else 0.0
    return pickrates

def calculate_agent_winrate(agent: str, map: str, map_df: pd.DataFrame = None) -> float:
    # Reuse a previously loaded map DataFrame when one is supplied
    df = map_df if map_df is not None else read_map_df(map)
    agent_col = f"agent_picks_{agent}"

    if agent_col not in df.columns or "result" not in df.columns:
        return 0.0

    # Count wins and losses using pandas rather than a Python loop
    agent_results = df.loc[df[agent_col].eq(True), "result"]
    results = agent_results.value_counts()
    wins = int(results.get("win", 0))
    losses = int(results.get("loss", 0))
    total = wins + losses
    return wins / total if total > 0 else 0.0

def calculate_all_agents_winrates(map: str) -> dict:
    # Load the map data once, then reuse it for every agent
    map_df = read_map_df(map)
    agents = get_agents_list()
    agents_win_pct_dict = {}

    for agent in agents:
        agents_win_pct_dict[agent] = calculate_agent_winrate(agent, map, map_df)

    return agents_win_pct_dict

def calculate_agent_non_mirror_winrate(agent: str, map: str, map_df: pd.DataFrame = None) -> float:
    # Reuse a previously loaded map DataFrame when one is supplied
    df = map_df if map_df is not None else read_map_df(map)
    agent_col = "agent_picks_" + agent

    if agent_col not in df.columns or "result" not in df.columns or "match_code" not in df.columns:
        return 0.0

    # Keep only matches where the agent was picked
    shrunken_df = df.loc[df[agent_col].eq(True), ["match_code", "result"]]

    # Remove mirrored picks: discard every match_code appearing more than once
    shrunken_df = shrunken_df.drop_duplicates(
        subset="match_code",
        keep=False
    )

    # Count wins and losses using pandas rather than a Python loop
    results = shrunken_df["result"].value_counts()
    wins = int(results.get("win", 0))
    losses = int(results.get("loss", 0))
    total = wins + losses
    return wins / total if total > 0 else 0.0

def calculate_all_agents_non_mirror_winrates(map: str) -> dict:
    # Load the map data once, then reuse it for every agent
    map_df = read_map_df(map)
    agents = get_agents_list()
    agents_nmwr_dict = {}

    for agent in agents:
        agents_nmwr_dict[agent] = calculate_agent_non_mirror_winrate(agent, map, map_df)

    return agents_nmwr_dict

def create_all_agents_pickrate_winrate_dict(map: str) -> dict:
    res_dict = {}
    agent_pickrates = get_map_pickrates(map)

    # Load the map once for both sets of win-rate calculations
    map_df = read_map_df(map)
    agents = get_agents_list()
    agent_winrates = {
        agent: calculate_agent_winrate(agent, map, map_df)
        for agent in agents
    }
    agent_nmwr = {
        agent: calculate_agent_non_mirror_winrate(agent, map, map_df)
        for agent in agents
    }

    for agent in agents:
        res_dict[agent] = {
            "pickrate": agent_pickrates[agent],
            "winrate": agent_winrates[agent],
            "nmwr": agent_nmwr[agent]
        }
    return res_dict


# BUILD PAGE FUNCTIONS ==========
def filter_comps_with_agents(df: pd.DataFrame, chosen: list) -> pd.DataFrame:
    # Keep only comps (rows) that contain EVERY chosen agent
    mask = pd.Series(True, index=df.index)
    for agent in chosen:
        agent_col = "agent_picks_" + agent
        if agent_col not in df.columns:
            return df.iloc[0:0]
        mask &= df[agent_col].eq(True)
    return df[mask]

def count_co_picks(chosen_df: pd.DataFrame, chosen: list, agents_list: list) -> dict:
    # For each agent not already chosen, count how many of the filtered comps include it
    counts = {}
    for agent in agents_list:
        if agent in chosen:
            continue
        agent_col = "agent_picks_" + agent
        if agent_col in chosen_df.columns:
            counts[agent] = int(chosen_df[agent_col].eq(True).sum())
        else:
            counts[agent] = 0
    return counts

def calculate_agents_pickrates_given_current_comp(current_comp: list, map_df: pd.DataFrame) -> dict:
    chosen_df = filter_comps_with_agents(map_df, current_comp)
    total_comps = len(chosen_df)

    if total_comps == 0:
        return {}

    agent_picks_dict = count_co_picks(chosen_df, current_comp, agents_list=get_agents_list())
    return {
        agent: count / total_comps
        for agent, count in agent_picks_dict.items()
    }

def calculate_lift(conditional_pickrates: dict, map_pickrates: dict) -> dict:
    lift_dict = {}
    for agent, conditional_rate in conditional_pickrates.items():
        map_rate = map_pickrates.get(agent, 0)
        if map_rate > 0:
            lift_dict[agent] = conditional_rate / map_rate
        else:
            lift_dict[agent] = 0
    return lift_dict

def calculate_bayesian_winrate(wins: int, matches: int, prior_wr: float, alpha: int = 20) -> float:
    if matches == 0:
        return prior_wr
    return (wins + alpha * prior_wr) / (matches + alpha)

def calculate_winrate_stats(comps_df: pd.DataFrame, prior_wr: float, alpha: int = 20) -> dict:
    total_matches = len(comps_df)
    if total_matches == 0:
        return {
            "wins": 0,
            "matches": 0,
            "raw_winrate": 0,
            "adjusted_winrate": prior_wr
        }

    wins = int((comps_df["result"] == "win").sum())
    raw_winrate = wins / total_matches
    adjusted_winrate = calculate_bayesian_winrate(wins, total_matches, prior_wr, alpha)
    return {
        "wins": wins,
        "matches": total_matches,
        "raw_winrate": raw_winrate,
        "adjusted_winrate": adjusted_winrate
    }

def calculate_conditional_winrate_improvement(current_comp_df: pd.DataFrame, candidate_comp_df: pd.DataFrame, prior_wr: float, alpha: int = 20) -> float:
    current_stats = calculate_winrate_stats(
        current_comp_df, prior_wr, alpha
    )
    candidate_stats = calculate_winrate_stats(
        candidate_comp_df, prior_wr, alpha
    )
    return (
        candidate_stats["adjusted_winrate"]
        - current_stats["adjusted_winrate"]
    )

def get_highest_pickrate_agents(map: str, n: int, data: dict) -> dict:
    # data maps agent names to numeric pick-rate scores
    most_picked_tupL = heapq.nlargest(n, data.items(), key=lambda item: item[1])
    agents_data = read_agents_data_from_json()
    most_picked_agents_data = {
        agent: agents_data[agent]["archetype"]
        for agent, _ in most_picked_tupL
        if agent in agents_data
    }
    return most_picked_agents_data

def calculate_class_coverage(comp: list, agents_data: dict = None) -> dict:
    if agents_data is None:
        agents_data = read_agents_data_from_json()

    # Count how many selected agents belong to each class
    distribution = {
        agent_class: 0
        for agent_class in {
            data["class"]
            for data in agents_data.values()
            if data.get("class")
        }
    }

    for agent in comp:
        agent_class = agents_data.get(agent, {}).get("class")

        if agent_class in distribution:
            distribution[agent_class] += 1

    # Percentage of available classes represented
    total_classes = len(distribution)
    covered_classes = sum(
        count > 0 for count in distribution.values()
    )

    coverage = (
        covered_classes / total_classes
        if total_classes > 0 else 0
    )

    return {
        "coverage": coverage,
        "distribution": distribution
    }


def calculate_archetype_coverage(comp: list, agents_data: dict = None) -> dict:
    if agents_data is None:
        agents_data = read_agents_data_from_json()

    # Get all possible archetypes from the metadata
    all_archetypes = {
        archetype
        for data in agents_data.values()
        for archetype in data.get("archetype", [])
    }

    distribution = {
        archetype: 0
        for archetype in all_archetypes
    }

    # Count each archetype represented by the selected agents
    for agent in comp:
        agent_archetypes = agents_data.get(agent, {}).get(
            "archetype", []
        )

        for archetype in agent_archetypes:
            if archetype in distribution:
                distribution[archetype] += 1

    total_archetypes = len(all_archetypes)
    covered_archetypes = sum(
        count > 0 for count in distribution.values()
    )

    coverage = (
        covered_archetypes / total_archetypes
        if total_archetypes > 0 else 0
    )

    return {
        "coverage": coverage,
        "distribution": distribution
    }


def calculate_composition_coverage(comp: list, agents_data: dict = None) -> dict:
    if agents_data is None:
        agents_data = read_agents_data_from_json()

    return {
        "class_analysis": calculate_class_coverage(
            comp, agents_data
        ),
        "archetype_analysis": calculate_archetype_coverage(
            comp, agents_data
        )
    }

def calculate_utility_coverage(comp: list, agent_utilities: dict, all_utilities: list) -> float:
    covered_utilities = set()
    for agent in comp:
        covered_utilities.update(
            agent_utilities.get(agent, [])
        )
    return len(covered_utilities.intersection(all_utilities)) / len(all_utilities) if all_utilities else 0

def calculate_candidate_statistics(
    current_comp: list,
    map: str,
    agent_utilities: dict = None,
    all_utilities: list = None,
    alpha: int = 20
) -> dict:
    map_df = read_map_df(map)
    if map_df.empty or "result" not in map_df.columns:
        return {}

    # General map win rate (Bayesian prior)
    map_wins = int((map_df["result"] == "win").sum())
    prior_wr = map_wins / len(map_df)

    # Compositions containing the current selection
    current_comp_df = filter_comps_with_agents(map_df, current_comp)

    if current_comp_df.empty:
        return {}

    # Calculate conditional pick rates and lift
    conditional_rates = calculate_agents_pickrates_given_current_comp(
        current_comp, map_df
    )
    map_rates = get_map_pickrates(map)
    lift_dict = calculate_lift(conditional_rates, map_rates)

    # Baseline performance of the current composition
    baseline_stats = calculate_winrate_stats(
        current_comp_df, prior_wr, alpha
    )

    # Read the agent metadata once for this calculation
    agents_data = read_agents_data_from_json()
    current_coverage = calculate_composition_coverage(
        current_comp, agents_data
    )
    results = {}

    for agent in agents_data:
        if agent in current_comp:
            continue

        agent_col = "agent_picks_" + agent
        if agent_col not in map_df.columns:
            continue

        # Find compositions containing current selection + candidate
        candidate_comp = current_comp + [agent]
        candidate_df = filter_comps_with_agents(map_df, candidate_comp)
        support = len(candidate_df)

        # Performance statistics
        win_stats = calculate_winrate_stats(
            candidate_df, prior_wr, alpha
        )
        win_improvement = (
            win_stats["adjusted_winrate"]
            - baseline_stats["adjusted_winrate"]
        )

        # Composition quality
        candidate_coverage = calculate_composition_coverage(candidate_comp, agents_data)
        class_gain = (
            candidate_coverage["class_analysis"]["coverage"]
            - current_coverage["class_analysis"]["coverage"]
        )
        archetype_gain = (
            candidate_coverage["archetype_analysis"]["coverage"]
            - current_coverage["archetype_analysis"]["coverage"]
        )

        utility_coverage = None
        if agent_utilities is not None and all_utilities is not None:
            utility_coverage = calculate_utility_coverage(
                candidate_comp,
                agent_utilities,
                all_utilities
            )

        results[agent] = {
            "conditional_pick_rate": conditional_rates.get(agent, 0),
            "map_pick_rate": map_rates.get(agent, 0),
            "lift": lift_dict.get(agent, 0),
            "support": support,
            "wins": win_stats["wins"],
            "raw_winrate": win_stats["raw_winrate"],
            "adjusted_winrate": win_stats["adjusted_winrate"],
            "winrate_improvement": win_improvement,
            "class_coverage": candidate_coverage["class_analysis"]["coverage"],
            "class_distribution": candidate_coverage["class_analysis"]["distribution"],
            "archetype_coverage": candidate_coverage["archetype_analysis"]["coverage"],
            "archetype_distribution": candidate_coverage["archetype_analysis"]["distribution"],
            "class_gain": class_gain,
            "archetype_gain": archetype_gain,
            "utility_coverage": utility_coverage
        }

    return results

def get_suggestions(comp: list, map: str, n: int = 4) -> dict:
    # No agents selected: use general map pick rates
    if len(comp) == 0:
        return get_highest_pickrate_agents(
            map, n, get_map_pickrates(map)
        )

    # Calculate statistics for all candidate agents
    stats = calculate_candidate_statistics(
        current_comp=comp,
        map=map
    )

    # Rank candidates by conditional pick rate
    ranked_agents = {}
    for agent, data in stats.items():
        # Normalise win-rate improvement to 0-1
        win_score = (
            data["winrate_improvement"] + 1
        ) / 2

        # Normalise coverage gains
        class_score = min(1, max(0, data["class_gain"] * 4))
        archetype_score = min(1, max(0, data["archetype_gain"] * 8))

        # Calculate final score
        score = (
            0.45 * data["conditional_pick_rate"]
            + 0.30 * win_score
            + 0.15 * class_score
            + 0.10 * archetype_score
        )

        ranked_agents[agent] = score

    print(ranked_agents)
    return get_highest_pickrate_agents(
        map, n, ranked_agents
    )

def get_comp_stats(comp: list, map: str) -> dict:
    # Validate the composition
    if len(comp) != 5 or len(set(comp)) != 5:
        return {}

    # Load map data
    map_df = read_map_df(map)

    if map_df.empty or "result" not in map_df.columns:
        return {}

    # Check that all selected agents exist in the dataset
    agent_cols = ["agent_picks_" + agent for agent in comp]

    if not all(col in map_df.columns for col in agent_cols):
        return {}

    # Find compositions containing all five selected agents
    exact_comp_df = filter_comps_with_agents(map_df, comp)

    # Keep only rows containing exactly five agents
    all_agent_cols = [
        col for col in map_df.columns
        if col.startswith("agent_picks_")
    ]

    exact_comp_df = exact_comp_df.loc[
        exact_comp_df[all_agent_cols].eq(True).sum(axis=1) == 5
    ]

    # Calculate exact composition statistics
    support = len(exact_comp_df)
    wins = int((exact_comp_df["result"] == "win").sum())

    # Calculate map's overall win rate as prior
    map_wins = int((map_df["result"] == "win").sum())
    prior_wr = map_wins / len(map_df)

    # Calculate Bayesian-adjusted win rate
    win_rate = calculate_bayesian_winrate(
        wins=wins,
        matches=support,
        prior_wr=prior_wr,
        alpha=20
    )

    # Calculate composition pick rate
    pick_rate = support / len(map_df)

    # Calculate class & archetype coverage stats
    coverage_stats = calculate_composition_coverage(comp)

    return {
        "win_rate": win_rate,
        "pick_rate": pick_rate,
        "support": support,
        **coverage_stats
    }


# COMPARE PAGE FUNCTIONS ======



# FOR TESTING ONLY ==========
def main():
    # print(get_suggestions(["yoru", "harbor"], "abyss"))
    # print("======")
    # print(get_comp_stats(["yoru", "waylay", "harbor", "astra", "sova"], "abyss"))
    # print("=======")
    # print(get_comp_stats(["neon", "fade", "omen", "viper", "vyse"], "lotus"))
    # print("======")
    print(get_comp_stats(["raze", "iso", "omen", "viper", "chamber"], "lotus"))
    print("======")
    # print(get_suggestions(["yoru"], "sunset"))

if __name__ == "__main__":
    main()