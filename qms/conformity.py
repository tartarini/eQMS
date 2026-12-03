"""Essential Requirements (UK MDR 2002) and General Safety and Performance Requirements (EU MDR)
checklists for a device's technical file.

The summaries below paraphrase Annex I of Directive 93/42/EEC (as it applies in Great Britain
under UK MDR 2002, SI 2002/618) and Annex I of Regulation (EU) 2017/745. They are prompts, not
the legal text: check each against the regulation before relying on the checklist. Every row
starts undecided: the team records whether it applies, why not, the method of compliance and the
evidence. Nothing is marked "not applicable" automatically.
"""
from django.db import transaction

UK_MDR_ESSENTIAL_REQUIREMENTS = [
    ("1", "Safe when used as intended by the intended users; risks acceptable against the "
          "benefit; use error reduced through ergonomic design and the users' knowledge and "
          "training."),
    ("2", "Design solutions follow safety principles and the generally acknowledged state of the "
          "art: eliminate or reduce risks, protect against those that remain, inform users of "
          "residual risks."),
    ("3", "Achieves the performance the manufacturer claims, for the intended purpose."),
    ("4", "Characteristics and performance are not adversely affected over the device's lifetime "
          "under normal use."),
    ("5", "Characteristics and performance are not adversely affected by transport and storage."),
    ("6", "Any undesirable side-effect is an acceptable risk when weighed against the intended "
          "performance."),
    ("6a", "Conformity with the Essential Requirements includes a clinical evaluation (Annex X)."),
    ("7", "Chemical, physical and biological properties."),
    ("8", "Infection and microbial contamination."),
    ("9.1", "Safe when combined with other devices or equipment; restrictions on use stated in "
            "the labelling or instructions."),
    ("9.2", "Risks from the device's environment and physical features minimised."),
    ("9.3", "Risk of fire or explosion minimised."),
    ("10", "Devices with a measuring function: accuracy, stability and units of measurement."),
    ("11", "Protection against radiation."),
    ("12.1", "Electronic programmable systems: repeatability, reliability and performance for "
             "the intended use; risks from a single fault condition reduced."),
    ("12.1a", "Software is validated according to the state of the art, taking into account the "
              "development lifecycle, risk management, validation and verification."),
    ("12.2", "Devices relying on an internal power source: a means of checking its state."),
    ("12.3", "Devices relying on an external power source: an alarm for power failure."),
    ("12.4", "Devices that monitor clinical parameters: alarms for situations that could lead to "
             "death or severe deterioration."),
    ("12.5", "Electromagnetic fields that could impair other devices minimised."),
    ("12.6", "Protection against electrical risks."),
    ("12.7", "Protection against mechanical and thermal risks."),
    ("12.8", "Protection against risks from supplying energy or substances to the patient."),
    ("12.9", "Function of controls and indicators clearly specified on the device."),
    ("13.1", "Each device is accompanied by the information needed to use it safely and to "
             "identify the manufacturer, taking account of the users' training and knowledge."),
    ("13.2", "Information given as symbols or colours conforms to harmonised standards, or is "
             "described in the documentation."),
    ("13.3", "The label carries the required particulars (manufacturer, device identification, "
             "version or lot, warnings, UK Responsible Person where applicable)."),
    ("13.6", "The instructions for use carry the required particulars, including intended "
             "purpose, performance, residual risks, warnings and how to use the device safely."),
]

EU_MDR_GSPRS = [
    ("1", "Achieves the intended performance; safe and effective; risks acceptable against the "
          "benefits, taking account of the state of the art."),
    ("2", "Risks reduced as far as possible without adversely affecting the benefit-risk ratio."),
    ("3", "A risk management system is established, implemented, documented and maintained "
          "throughout the lifecycle."),
    ("4", "Risk control measures follow the priority order: safe design, protection, "
          "information for safety; residual risks acceptable."),
    ("5", "Use error reduced: ergonomic features and the environment of use; the users' "
          "knowledge, training and condition."),
    ("6", "Characteristics and performance maintained over the device's lifetime."),
    ("7", "Characteristics and performance not adversely affected by transport and storage."),
    ("8", "Known and foreseeable risks and undesirable side-effects minimised and acceptable."),
    ("9", "Products without an intended medical purpose (Annex XVI)."),
    ("10", "Chemical, physical and biological properties."),
    ("11", "Infection and microbial contamination."),
    ("12", "Devices incorporating a medicinal substance or composed of substances absorbed by "
           "the body."),
    ("13", "Devices incorporating materials of biological origin."),
    ("14.1", "Safe in combination with other devices or equipment; restrictions on use stated."),
    ("14.2", "Risks from the device's environment and physical features removed or reduced."),
    ("14.5", "Devices intended to operate with other devices or products are interoperable and "
             "compatible, reliably and safely."),
    ("15", "Devices with a diagnostic or measuring function: accuracy, precision and stability."),
    ("16", "Protection against radiation."),
    ("17.1", "Electronic programmable systems, including software, achieve repeatability, "
             "reliability and performance for the intended use; single fault conditions "
             "addressed."),
    ("17.2", "Software is developed and manufactured according to the state of the art, taking "
             "into account the development lifecycle, risk management including information "
             "security, verification and validation."),
    ("17.3", "Software for use with mobile computing platforms takes account of the platform's "
             "features and the external environment of use."),
    ("17.4", "Minimum requirements for hardware, IT network characteristics and IT security "
             "measures, including protection against unauthorised access, are set out."),
    ("18", "Other requirements for active devices and devices connected to them (alarms, power, "
           "electromagnetic compatibility, electrical safety)."),
    ("18.8", "Designed to protect, as far as possible, against unauthorised access that could "
             "stop the device working as intended."),
    ("20", "Protection against mechanical and thermal risks."),
    ("21", "Protection against risks from supplying energy or substances to the patient."),
    ("22", "Devices for use by lay persons: designed for their skills and means, with reduced "
           "risk of use error."),
    ("23.1", "General requirements for the information supplied by the manufacturer."),
    ("23.2", "Information on the label."),
    ("23.4", "Information in the instructions for use, including intended purpose, performance, "
             "residual risks, warnings and, for software, the minimum IT requirements."),
]

FRAMEWORK_ROWS = {"uk_mdr": UK_MDR_ESSENTIAL_REQUIREMENTS, "eu_mdr": EU_MDR_GSPRS}


def frameworks_for(device) -> list:
    """The checklists a device needs, from the markets it has a classification for."""
    out = []
    if device.uk_classification:
        out.append("uk_mdr")
    if device.eu_classification:
        out.append("eu_mdr")
    return out or ["uk_mdr"]


@transaction.atomic
def seed(device, framework, actor=None) -> int:
    """Add the framework's rows the device doesn't have yet. Returns how many were added."""
    from .models import ConformityRequirement
    existing = set(ConformityRequirement.objects.filter(device=device, framework=framework)
                   .values_list("number", flat=True))
    added = 0
    for position, (number, text) in enumerate(FRAMEWORK_ROWS[framework]):
        if number in existing:
            continue
        row = ConformityRequirement(device=device, framework=framework, number=number,
                                    requirement=text, position=position)
        row.save(_actor=actor)
        added += 1
    return added
