"""MCP server for OpenDDE.

Exposes the six verified use cases of OpenDDE, an open-source all-atom
biomolecular structure prediction and design engine, over the
``scripts/use_case_*.py`` CLI layer.

Four use cases have a synchronous form (blocks until done) and a ``submit_*``
form that returns a job id. Two -- TFG antibody-antigen docking and de novo
binder design -- are submit-only, because both run for many minutes at their
defaults; see their docstrings. All six have a ``submit_*`` form, and the usual
five job management tools cover status, result, log, cancellation and listing.

Every job runs under ``<mcp_root>/env/bin/python`` with ``PYTHONNOUSERSITE=1``
and cwd set to the MCP root. File access is contained to the MCP installation
directory; widen it with ``OPENDDE_ALLOWED_ROOTS`` (os.pathsep-separated).

Note on this host: OpenDDE reports that the sm80 ``flashpairformer`` CUDA
kernel cannot be built ("Could not find an nvcc compiler matching PyTorch CUDA
13.0") and falls back to a portable Triton member. Results are correct;
throughput is lower.

Upstream: OpenDDE (`opendde json|msa|mt|prep|pred`).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Literal, Optional

from fastmcp import FastMCP

SCRIPT_DIR = Path(__file__).resolve().parent
MCP_ROOT = SCRIPT_DIR.parent
SCRIPTS_DIR = MCP_ROOT / "scripts"
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(SCRIPTS_DIR))

from jobs.manager import job_manager  # noqa: E402

try:
    from loguru import logger
except ImportError:  # pragma: no cover
    import logging

    logger = logging.getLogger(__name__)

logger.info(f"OpenDDE MCP server starting (scripts={SCRIPTS_DIR})")

mcp = FastMCP("OpenDDE")

# OpenDDE's CLI takes its switches as the literal words "true"/"false"
# (click BOOLEAN), so these pass through as strings rather than booleans.
BoolFlag = Literal["true", "false"]
ModelName = Literal["opendde_v1", "opendde_v2"]
Dtype = Literal["bf16", "fp32"]
Device = Literal["auto", "cpu", "cuda", "mps"]
PrepMode = Literal["msa", "mt", "prep"]
JobState = Literal["pending", "running", "completed", "failed", "cancelled"]

# Measured on this host, end-to-end through these tools: structure_to_json on
# the 7pzb demo takes 10.0 s, a 200-token cofold prediction at sample=1,
# step=25 takes 35 s, and the five-job distance-constraint demo takes 220 s.
# 900 s leaves room for larger inputs and a raised sample/step budget while
# keeping the sync tools inside a sensible interactive ceiling; anything that
# needs longer belongs on the submit_* path.
SYNC_TIMEOUT = 900.0


# ==============================================================================
# Job management
# ==============================================================================

@mcp.tool()
def get_job_status(job_id: str) -> dict:
    """Get the status of a submitted job.

    Args:
        job_id: Job ID returned by a submit_* tool.
    """
    return job_manager.get_job_status(job_id)


@mcp.tool()
def get_job_result(job_id: str) -> dict:
    """Get the result of a finished job.

    Args:
        job_id: Job ID of a completed job.
    """
    return job_manager.get_job_result(job_id)


@mcp.tool()
def get_job_log(job_id: str, tail: int = 50) -> dict:
    """Get the tail of a job's log.

    Args:
        job_id: Job ID to inspect.
        tail: Number of trailing lines to return (0 for the whole log).
    """
    return job_manager.get_job_log(job_id, tail=tail)


@mcp.tool()
def cancel_job(job_id: str) -> dict:
    """Request cancellation of a running job.

    Args:
        job_id: Job ID to cancel.
    """
    return job_manager.cancel_job(job_id)


@mcp.tool()
def list_jobs(status: Optional[JobState] = None) -> dict:
    """List submitted jobs, most recent first.

    Args:
        status: Optional filter: pending, running, completed, failed, cancelled.
    """
    return job_manager.list_jobs(status=status)


# ==============================================================================
# Synchronous tools
# ==============================================================================

@mcp.tool()
def predict_cofold_structure(
    input_file: str,
    out_dir: str,
    model_name: ModelName = "opendde_v2",
    use_msa: BoolFlag = "false",
    use_template: BoolFlag = "false",
    use_rna_msa: BoolFlag = "false",
    sample: int = 1,
    step: int = 25,
    cycle: int = 10,
    seeds: Optional[str] = None,
    dtype: Dtype = "bf16",
    device: Device = "auto",
) -> dict:
    """Predict an all-atom structure, co-folding protein, DNA, RNA, ligand and ion entities.

    Writes one mmCIF per sample plus summary and full confidence JSONs. With
    use_msa/use_template/use_rna_msa all "false" the run is fully offline;
    turning use_msa on makes OpenDDE query the public ColabFold MMseqs2 API for
    any chain whose MSA the input JSON does not already supply.

    Args:
        input_file: OpenDDE input JSON file, or a directory of them.
        out_dir: Directory to write predictions to.
        model_name: Model name: opendde_v1 or opendde_v2.
        use_msa: "true" to search/use a protein MSA (needs internet when the
            input JSON has none).
        use_template: "true" to search/use structural templates.
        use_rna_msa: "true" to search/use an RNA MSA (needs the large
            NT-RNA/Rfam/RNAcentral databases).
        sample: Number of diffusion samples.
        step: Diffusion steps. 25 is a fast demo setting; use 200 for production.
        cycle: Pairformer recycling cycles.
        seeds: Comma-separated seeds; overrides modelSeeds in the input JSON.
        dtype: Inference dtype: bf16 or fp32.
        device: Inference device: auto, cpu, cuda or mps.
    """
    return job_manager.run_sync(
        "use_case_1_cofold_predict.py",
        {"input": input_file, "out_dir": out_dir, "model_name": model_name,
         "use_msa": use_msa, "use_template": use_template, "use_rna_msa": use_rna_msa,
         "sample": sample, "step": step, "cycle": cycle, "seeds": seeds,
         "dtype": dtype, "device": device},
        timeout_seconds=SYNC_TIMEOUT,
    )


@mcp.tool()
def predict_with_distance_constraint(
    input_file: str,
    out_dir: str,
    model_name: ModelName = "opendde_v2",
    use_msa: BoolFlag = "true",
    sample: int = 1,
    step: int = 25,
    cycle: int = 10,
    seeds: Optional[str] = None,
    dtype: Dtype = "bf16",
    device: Device = "auto",
) -> dict:
    """Predict a structure conditioned on distance constraints (site, pair, ligand pocket).

    Uses opendde_v2's trained constraint embedder, so the constraint is declared
    in the input JSON's `distance_constraint` field rather than on the command
    line: `site` places a residue within max_distance of a source entity;
    `pair` holds two residue or ligand groups within
    [min_distance, max_distance].

    Args:
        input_file: OpenDDE input JSON carrying a `distance_constraint` field.
        out_dir: Directory to write predictions to.
        model_name: Model name. Only opendde_v2 carries the constraint embedder.
        use_msa: "true" to use MSAs. The bundled constraint example ships
            precomputed MSAs, so it stays offline.
        sample: Number of diffusion samples.
        step: Diffusion steps. 25 is a fast demo setting; use 200 for production.
        cycle: Pairformer recycling cycles.
        seeds: Comma-separated seeds; overrides modelSeeds in the input JSON.
        dtype: Inference dtype: bf16 or fp32.
        device: Inference device: auto, cpu, cuda or mps.
    """
    return job_manager.run_sync(
        "use_case_2_distance_constraint.py",
        {"input": input_file, "out_dir": out_dir, "model_name": model_name,
         "use_msa": use_msa, "sample": sample, "step": step, "cycle": cycle,
         "seeds": seeds, "dtype": dtype, "device": device},
        timeout_seconds=SYNC_TIMEOUT,
    )


@mcp.tool()
def preprocess_msa_and_templates(
    input_file: str,
    out_dir: str,
    mode: PrepMode = "prep",
    seqres_database_path: Optional[str] = None,
    ntrna_database_path: Optional[str] = None,
    rfam_database_path: Optional[str] = None,
    rna_central_database_path: Optional[str] = None,
    nhmmer_n_cpu: Optional[int] = None,
) -> dict:
    """Search MSAs, templates and RNA MSAs, writing an updated input JSON.

    Fills in the feature paths an input JSON lacks so a later prediction can run
    offline. All modes need outbound network access for the ColabFold MMseqs2
    query; `mt` and `prep` may also trigger a one-time database download into
    $OPENDDE_ROOT_DIR/search_database/ (~220 MB for pdb_seqres, far larger for
    the RNA databases).

    Args:
        input_file: Input JSON to update. Mode "msa" also accepts a protein FASTA.
        out_dir: Directory to write search results and the updated JSON to.
        mode: Search granularity: "msa" (protein MSA), "mt" (MSA + template),
            "prep" (mt + RNA MSA).
        seqres_database_path: pdb_seqres database for template search
            (modes mt, prep). Auto-downloaded when unset.
        ntrna_database_path: NT-RNA database for RNA MSA search (mode prep).
        rfam_database_path: Rfam database for RNA MSA search (mode prep).
        rna_central_database_path: RNAcentral database for RNA MSA search
            (mode prep).
        nhmmer_n_cpu: CPU count for nhmmer (mode prep).
    """
    return job_manager.run_sync(
        "use_case_5_msa_template_preprocessing.py",
        {"input": input_file, "out_dir": out_dir, "mode": mode,
         "seqres_database_path": seqres_database_path,
         "ntrna_database_path": ntrna_database_path,
         "rfam_database_path": rfam_database_path,
         "rna_central_database_path": rna_central_database_path,
         "nhmmer_n_cpu": nhmmer_n_cpu},
        timeout_seconds=SYNC_TIMEOUT,
    )


@mcp.tool()
def structure_to_json(
    input_file: str,
    out_dir: str,
    altloc: str = "first",
    assembly_id: Optional[str] = None,
    include_discont_poly_poly_bonds: bool = False,
) -> dict:
    """Convert PDB/CIF structures into OpenDDE inference input JSONs.

    Writes one input JSON per structure, ready for predict_cofold_structure or
    for augmenting with constraints. CPU-only and fast (10.0 s measured
    end-to-end through this tool for the bundled 7pzb protein+DNA+ligand demo);
    ligand and residue identities are resolved against
    $OPENDDE_ROOT_DIR/common/components.cif, so no network is needed.

    Args:
        input_file: PDB/CIF file, or a directory of them.
        out_dir: Directory to write the generated JSONs to.
        altloc: "first" for the first altloc conformation of each residue, or
            an altloc letter ("A", "B", ...).
        assembly_id: Assembly ID for structure extension. None means no
            extension.
        include_discont_poly_poly_bonds: Include discontinuous
            polymer-polymer bonds.
    """
    return job_manager.run_sync(
        "use_case_6_structure_to_json.py",
        {"input": input_file, "out_dir": out_dir, "altloc": altloc,
         "assembly_id": assembly_id,
         "include_discont_poly_poly_bonds": include_discont_poly_poly_bonds},
        timeout_seconds=SYNC_TIMEOUT,
    )


# ==============================================================================
# Asynchronous (submit) tools
# ==============================================================================

@mcp.tool()
def submit_cofold_prediction(
    input_file: str,
    out_dir: str,
    model_name: ModelName = "opendde_v2",
    use_msa: BoolFlag = "false",
    use_template: BoolFlag = "false",
    use_rna_msa: BoolFlag = "false",
    sample: int = 1,
    step: int = 25,
    cycle: int = 10,
    seeds: Optional[str] = None,
    dtype: Dtype = "bf16",
    device: Device = "auto",
    job_name: Optional[str] = None,
) -> dict:
    """Submit an all-atom co-folding prediction as a background job.

    Use this rather than predict_cofold_structure for production settings
    (sample 5, step 200) or for large complexes, which run well past an
    interactive timeout.

    Args:
        input_file: OpenDDE input JSON file, or a directory of them.
        out_dir: Directory to write predictions to.
        model_name: Model name: opendde_v1 or opendde_v2.
        use_msa: "true" to search/use a protein MSA (needs internet when the
            input JSON has none).
        use_template: "true" to search/use structural templates.
        use_rna_msa: "true" to search/use an RNA MSA.
        sample: Number of diffusion samples.
        step: Diffusion steps. 200 for production.
        cycle: Pairformer recycling cycles.
        seeds: Comma-separated seeds; overrides modelSeeds in the input JSON.
        dtype: Inference dtype: bf16 or fp32.
        device: Inference device: auto, cpu, cuda or mps.
        job_name: Optional label for the job.
    """
    return job_manager.submit_job(
        "use_case_1_cofold_predict.py",
        {"input": input_file, "out_dir": out_dir, "model_name": model_name,
         "use_msa": use_msa, "use_template": use_template, "use_rna_msa": use_rna_msa,
         "sample": sample, "step": step, "cycle": cycle, "seeds": seeds,
         "dtype": dtype, "device": device},
        job_name,
    )


@mcp.tool()
def submit_distance_constraint_prediction(
    input_file: str,
    out_dir: str,
    model_name: ModelName = "opendde_v2",
    use_msa: BoolFlag = "true",
    sample: int = 1,
    step: int = 25,
    cycle: int = 10,
    seeds: Optional[str] = None,
    dtype: Dtype = "bf16",
    device: Device = "auto",
    job_name: Optional[str] = None,
) -> dict:
    """Submit a distance-constraint conditioned prediction as a background job.

    Args:
        input_file: OpenDDE input JSON carrying a `distance_constraint` field.
        out_dir: Directory to write predictions to.
        model_name: Model name. Only opendde_v2 carries the constraint embedder.
        use_msa: "true" to use MSAs.
        sample: Number of diffusion samples.
        step: Diffusion steps. 200 for production.
        cycle: Pairformer recycling cycles.
        seeds: Comma-separated seeds; overrides modelSeeds in the input JSON.
        dtype: Inference dtype: bf16 or fp32.
        device: Inference device: auto, cpu, cuda or mps.
        job_name: Optional label for the job.
    """
    return job_manager.submit_job(
        "use_case_2_distance_constraint.py",
        {"input": input_file, "out_dir": out_dir, "model_name": model_name,
         "use_msa": use_msa, "sample": sample, "step": step, "cycle": cycle,
         "seeds": seeds, "dtype": dtype, "device": device},
        job_name,
    )


@mcp.tool()
def submit_tfg_antibody_antigen_docking(
    input_file: str,
    out_dir: str,
    model_name: ModelName = "opendde_v2",
    use_msa: BoolFlag = "true",
    use_tfg_guidance: BoolFlag = "true",
    enable_tf32: BoolFlag = "false",
    seeds: str = "101",
    sample: int = 1,
    step: int = 25,
    cycle: int = 10,
    dtype: Dtype = "bf16",
    device: Device = "auto",
    check: bool = False,
    job_name: Optional[str] = None,
) -> dict:
    """Submit Training-Free Guidance antibody-antigen docking as a background job.

    Submit-only, with no synchronous form: TFG runs the guidance gradient at
    every diffusion step with TF32 disabled, so even the demo settings take many
    minutes on an antibody-antigen complex and a sync call would time out.
    Poll with get_job_status and collect with get_job_result.

    The interface knowledge goes in the input JSON's `constraint` field, either
    as `constraint.contact` (antibody residue <-> antigen residue pairs) or
    `constraint.epitope` (antigen epitope residues only).

    Args:
        input_file: Input JSON with a `constraint.contact` or `constraint.epitope`
            field.
        out_dir: Directory to write predictions to.
        model_name: Model name: opendde_v1 or opendde_v2.
        use_msa: "true" to use MSAs. The bundled 1a14 example ships
            precomputed MSAs.
        use_tfg_guidance: "true" to enable TFG. Set "false" for an
            unconstrained baseline on the same input.
        enable_tf32: "true" to enable TF32 matmuls. Left "false" for TFG: the
            guidance gradients need the full FP32 mantissa.
        seeds: Comma-separated seeds.
        sample: Number of diffusion samples.
        step: Diffusion steps. 200 for production.
        cycle: Pairformer recycling cycles.
        dtype: Inference dtype: bf16 or fp32.
        device: Inference device: auto, cpu, cuda or mps.
        check: Run the bundled check_constraints.py on the predictions
            afterward and include its report in the result metadata.
        job_name: Optional label for the job.
    """
    return job_manager.submit_job(
        "use_case_3_tfg_antibody_antigen_docking.py",
        {"input": input_file, "out_dir": out_dir, "model_name": model_name,
         "use_msa": use_msa, "use_tfg_guidance": use_tfg_guidance,
         "enable_tf32": enable_tf32, "seeds": seeds, "sample": sample,
         "step": step, "cycle": cycle, "dtype": dtype, "device": device,
         "check": check},
        job_name,
    )


@mcp.tool()
def submit_binder_design(
    input_file: str,
    out_dir: str,
    checkpoint: Optional[str] = None,
    model_name: ModelName = "opendde_v2",
    use_msa: BoolFlag = "true",
    sample: int = 5,
    step: int = 200,
    cycle: int = 10,
    seeds: Optional[str] = None,
    dtype: Dtype = "bf16",
    device: Device = "auto",
    job_name: Optional[str] = None,
) -> dict:
    """Submit de novo binder / CDR backbone design at masked positions as a background job.

    Submit-only, with no synchronous form: design needs 5 samples at 200
    diffusion steps for usable backbones, which takes many minutes and would
    exceed any interactive timeout. Poll with get_job_status and collect with
    get_job_result.

    Masked polymer positions are written as `X` in `proteinChain.sequence` (or
    `N`/`X` for RNA/DNA) in the input JSON, and their MSA/template identity is
    cleared automatically. The design-optimized checkpoint `opendde_v2_co.pt`
    shares the opendde_v2 architecture, so model_name stays opendde_v2 while
    `checkpoint` points at the design weights.

    Downstream, run an inverse-folding model (SolubleMPNN, ProteinMPNN) on the
    output .cif to decode the masked positions, then refold with
    submit_cofold_prediction to rank candidates.

    Args:
        input_file: Design job JSON with masked (X / N) polymer positions.
        out_dir: Directory to write designed backbones to.
        checkpoint: Path to the design checkpoint. Defaults to
            $OPENDDE_ROOT_DIR/checkpoint/opendde_v2_co.pt.
        model_name: Architecture the checkpoint belongs to; opendde_v2_co.pt
            is an opendde_v2 model.
        use_msa: "true" to use MSAs. The bundled design input ships an empty
            MSA for the masked chain.
        sample: Number of designed backbones to generate.
        step: Diffusion steps. Design quality degrades sharply below 200.
        cycle: Pairformer recycling cycles.
        seeds: Comma-separated seeds; overrides modelSeeds in the input JSON.
        dtype: Inference dtype: bf16 or fp32.
        device: Inference device: auto, cpu, cuda or mps.
        job_name: Optional label for the job.
    """
    return job_manager.submit_job(
        "use_case_4_binder_design.py",
        {"input": input_file, "out_dir": out_dir, "checkpoint": checkpoint,
         "model_name": model_name, "use_msa": use_msa, "sample": sample,
         "step": step, "cycle": cycle, "seeds": seeds, "dtype": dtype,
         "device": device},
        job_name,
    )


@mcp.tool()
def submit_msa_template_preprocessing(
    input_file: str,
    out_dir: str,
    mode: PrepMode = "prep",
    seqres_database_path: Optional[str] = None,
    ntrna_database_path: Optional[str] = None,
    rfam_database_path: Optional[str] = None,
    rna_central_database_path: Optional[str] = None,
    nhmmer_n_cpu: Optional[int] = None,
    job_name: Optional[str] = None,
) -> dict:
    """Submit MSA / template / RNA-MSA preprocessing as a background job.

    Preferred over preprocess_msa_and_templates for mode "mt" or "prep" on a
    first run, when the pdb_seqres or RNA databases still have to download.

    Args:
        input_file: Input JSON to update. Mode "msa" also accepts a protein FASTA.
        out_dir: Directory to write search results and the updated JSON to.
        mode: Search granularity: "msa", "mt" or "prep".
        seqres_database_path: pdb_seqres database for template search
            (modes mt, prep). Auto-downloaded when unset.
        ntrna_database_path: NT-RNA database for RNA MSA search (mode prep).
        rfam_database_path: Rfam database for RNA MSA search (mode prep).
        rna_central_database_path: RNAcentral database for RNA MSA search
            (mode prep).
        nhmmer_n_cpu: CPU count for nhmmer (mode prep).
        job_name: Optional label for the job.
    """
    return job_manager.submit_job(
        "use_case_5_msa_template_preprocessing.py",
        {"input": input_file, "out_dir": out_dir, "mode": mode,
         "seqres_database_path": seqres_database_path,
         "ntrna_database_path": ntrna_database_path,
         "rfam_database_path": rfam_database_path,
         "rna_central_database_path": rna_central_database_path,
         "nhmmer_n_cpu": nhmmer_n_cpu},
        job_name,
    )


@mcp.tool()
def submit_structure_to_json(
    input_file: str,
    out_dir: str,
    altloc: str = "first",
    assembly_id: Optional[str] = None,
    include_discont_poly_poly_bonds: bool = False,
    job_name: Optional[str] = None,
) -> dict:
    """Submit PDB/CIF to OpenDDE input JSON conversion as a background job.

    Useful for a directory of many structures; a single structure is fast
    enough for structure_to_json.

    Args:
        input_file: PDB/CIF file, or a directory of them.
        out_dir: Directory to write the generated JSONs to.
        altloc: "first" for the first altloc conformation of each residue, or
            an altloc letter ("A", "B", ...).
        assembly_id: Assembly ID for structure extension. None means no
            extension.
        include_discont_poly_poly_bonds: Include discontinuous
            polymer-polymer bonds.
        job_name: Optional label for the job.
    """
    return job_manager.submit_job(
        "use_case_6_structure_to_json.py",
        {"input": input_file, "out_dir": out_dir, "altloc": altloc,
         "assembly_id": assembly_id,
         "include_discont_poly_poly_bonds": include_discont_poly_poly_bonds},
        job_name,
    )


if __name__ == "__main__":
    mcp.run()
