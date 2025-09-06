# app/render_tf.py
import os
from jinja2 import Environment, FileSystemLoader
from .schemas import PlanSpec

def render_tf(plan: PlanSpec, tf_dir: str, templates_dir: str) -> str:
    """Render Terraform templates based on PlanSpec"""
    env = Environment(loader=FileSystemLoader(templates_dir))

    if plan.deployment_type == "vm":
        template_file = "vm.tf.j2"
    elif plan.deployment_type == "container":
        template_file = "container.tf.j2"
    elif plan.deployment_type == "serverless":
        template_file = "serverless.tf.j2"
    else:
        raise ValueError(f"Unsupported deployment_type: {plan.deployment_type}")

    template = env.get_template(template_file)
    rendered = template.render(plan=plan)

    os.makedirs(tf_dir, exist_ok=True)
    tf_file = os.path.join(tf_dir, "main.tf")
    with open(tf_file, "w", encoding="utf-8") as f:
        f.write(rendered)

    print(f"[render_tf] Rendered {template_file} -> {tf_file}")
    return tf_file
