# app/workflow.py
from langgraph.graph import StateGraph, END
from .schemas import WorkflowState
from .services import (
    RepoAnalysisService, 
    PlanningService, 
    TerraformService
)


class DeploymentWorkflow:
    """Deployment workflow manager"""
    
    def __init__(self):
        self.graph = self._build_graph()
        self.compiled_graph = self.graph.compile()
    
    def _build_graph(self) -> StateGraph:
        """Build workflow graph"""
        graph = StateGraph(WorkflowState)
        
        # Add nodes
        graph.add_node("Repo", RepoAnalysisService.analyze_repo)
        graph.add_node("Plan", PlanningService.create_plan)
        graph.add_node("Render", TerraformService.render_templates)
        graph.add_node("Apply", TerraformService.apply_terraform)
        
        # Set edges
        graph.set_entry_point("Repo")
        graph.add_edge("Repo", "Plan")
        graph.add_edge("Plan", "Render")
        graph.add_edge("Render", "Apply")
        graph.add_edge("Apply", END)
        
        return graph
    
    def execute(self, state: WorkflowState) -> WorkflowState:
        """Execute workflow"""
        return self.compiled_graph.invoke(state)
