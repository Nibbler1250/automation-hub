"""MCP Memory knowledge graph indexer for fiscal documents.

Writes directly to the sqlite_vec.db used by the MCP Memory server,
using the same schema as the @modelcontextprotocol/server-memory tools.
"""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

# Default path for the MCP memory knowledge graph JSON
DEFAULT_MEMORY_FILE = Path.home() / ".local" / "share" / "mcp-memory" / "memory.json"


class MemoryGraphClient:
    """Client that indexes fiscal data into the MCP Memory knowledge graph.

    Uses the JSON file approach for compatibility with the memory MCP server.
    The server reads/writes a JSON file with entities and relations.
    """

    def __init__(self, memory_file: str | Path | None = None) -> None:
        self.memory_file = Path(memory_file) if memory_file else DEFAULT_MEMORY_FILE

    def _load_graph(self) -> dict:
        """Load the knowledge graph from JSON file."""
        if self.memory_file.exists():
            try:
                return json.loads(self.memory_file.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError) as e:
                logger.warning("Failed to load memory graph: %s", e)
        return {"entities": [], "relations": []}

    def _save_graph(self, graph: dict) -> None:
        """Save the knowledge graph to JSON file."""
        self.memory_file.parent.mkdir(parents=True, exist_ok=True)
        self.memory_file.write_text(
            json.dumps(graph, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _find_entity(self, graph: dict, name: str) -> dict | None:
        """Find an entity by name."""
        for entity in graph["entities"]:
            if entity["name"] == name:
                return entity
        return None

    def index_facture(self, facture: dict, email_subject: str = "") -> None:
        """Index a processed fiscal invoice into the knowledge graph."""
        fournisseur = facture.get("fournisseur", "Inconnu")
        date = facture.get("date", "unknown")
        montant = facture.get("montant", 0)
        company_id = facture.get("company_id", "personnel")

        entity_name = f"Facture_{fournisseur}_{date}".replace(" ", "_")

        observations = [
            f"Fournisseur: {fournisseur}",
            f"Montant: {montant:.2f}$" if montant else "Montant: N/A",
            f"Date: {date}",
            f"Société: {company_id}",
        ]

        if facture.get("categorie"):
            observations.append(f"Catégorie: {facture['categorie']}")
        if facture.get("deductible"):
            observations.append(f"Déductible: {facture['deductible']}")
        if facture.get("montant_tps"):
            observations.append(f"TPS: {facture['montant_tps']:.2f}$")
        if facture.get("montant_tvq"):
            observations.append(f"TVQ: {facture['montant_tvq']:.2f}$")
        if email_subject:
            observations.append(f"Courriel: {email_subject}")
        if facture.get("fiscal_category"):
            observations.append(f"Catégorie fiscale: {facture['fiscal_category']}")
        if facture.get("confidence"):
            observations.append(f"Confiance AI: {facture['confidence']:.0%}")
        if facture.get("status"):
            observations.append(f"Statut: {facture['status']}")

        try:
            graph = self._load_graph()

            # Update existing or create new entity
            existing = self._find_entity(graph, entity_name)
            if existing:
                # Merge observations (avoid duplicates)
                existing_obs = set(existing.get("observations", []))
                for obs in observations:
                    existing_obs.add(obs)
                existing["observations"] = list(existing_obs)
            else:
                graph["entities"].append({
                    "name": entity_name,
                    "entityType": "fiscal_invoice",
                    "observations": observations,
                })

            # Ensure vendor entity exists
            vendor_name = f"Vendor_{fournisseur}".replace(" ", "_")
            if not self._find_entity(graph, vendor_name):
                graph["entities"].append({
                    "name": vendor_name,
                    "entityType": "fiscal_vendor",
                    "observations": [f"Fournisseur: {fournisseur}"],
                })

            # Ensure relation exists
            relation = {
                "from": entity_name,
                "to": vendor_name,
                "relationType": "billed_by",
            }
            if relation not in graph["relations"]:
                graph["relations"].append(relation)

            # Link to Dossier_Impots_2025 if exists
            if self._find_entity(graph, "Dossier_Impots_2025"):
                rel_dossier = {
                    "from": entity_name,
                    "to": "Dossier_Impots_2025",
                    "relationType": "part_of",
                }
                if rel_dossier not in graph["relations"]:
                    graph["relations"].append(rel_dossier)

            self._save_graph(graph)
            logger.info("Indexed facture %s into memory graph", entity_name)

        except Exception as e:
            logger.warning("Failed to index facture into memory graph: %s", e)
