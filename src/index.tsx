import { DropdownItem, PanelSection, PanelSectionRow, SliderField, ToggleField } from "@decky/ui";
import { callable, definePlugin } from "@decky/api";
import { useEffect, useState } from "react";
import { FaClock } from "react-icons/fa";

export interface HudOptions {
  enabled: boolean;
  show_time: boolean;
  show_fps: boolean;
  show_battery: boolean;
  show_battery_time: boolean;
  hide_labels: boolean;
  position: string;
  background_alpha: number;
  background_color: string;
  font_size: number;
}

const DEFAULT_OPTIONS: HudOptions = {
  enabled: true,
  show_time: true,
  show_fps: true,
  show_battery: true,
  show_battery_time: true,
  hide_labels: false,
  position: "top-left",
  background_alpha: 0.5,
  background_color: "020202",
  font_size: 24,
};

const POSITIONS = [
  "top-left",
  "top-center",
  "top-right",
  "middle-left",
  "middle-right",
  "bottom-left",
  "bottom-center",
  "bottom-right",
];

const getOptions = callable<[], HudOptions>("get_options");
const setOptions = callable<[options: HudOptions], boolean>("set_options");

function Content() {
  const [options, setLocalOptions] = useState<HudOptions>(DEFAULT_OPTIONS);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    getOptions().then((saved) => {
      if (saved) setLocalOptions({ ...DEFAULT_OPTIONS, ...saved });
      setLoaded(true);
    });
  }, []);

  const update = (patch: Partial<HudOptions>) => {
    const next = { ...options, ...patch };
    setLocalOptions(next);
    if (loaded) void setOptions(next);
  };

  const positionIndex = POSITIONS.indexOf(options.position);

  return (
    <PanelSection title="Simple HUD">
      <PanelSectionRow>
        <ToggleField
          label="Enabled"
          description="Show the four-item bar. Steam overlay level 0 still hides it."
          checked={options.enabled}
          onChange={(checked) => update({ enabled: checked })}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField
          label="Time"
          checked={options.show_time}
          onChange={(checked) => update({ show_time: checked })}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField
          label="FPS"
          checked={options.show_fps}
          onChange={(checked) => update({ show_fps: checked })}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField
          label="Battery %"
          checked={options.show_battery}
          onChange={(checked) => update({ show_battery: checked })}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField
          label="Battery time left"
          description="Time remaining, shown next to the battery %."
          checked={options.show_battery_time}
          onChange={(checked) => update({ show_battery_time: checked })}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <ToggleField
          label="Hide FPS / BATT labels"
          description="Colours the labels the same as the background. Only reliable on a solid (100%) background."
          checked={options.hide_labels}
          onChange={(checked) => update({ hide_labels: checked })}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <DropdownItem
          label="Position"
          rgOptions={POSITIONS.map((position, i) => ({ data: i, label: position }))}
          selectedOption={positionIndex < 0 ? 0 : positionIndex}
          onChange={(option) => update({ position: POSITIONS[option.data] })}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <SliderField
          label="Background opacity"
          value={options.background_alpha}
          min={0}
          max={1}
          step={0.05}
          showValue
          onChange={(value) => update({ background_alpha: value })}
        />
      </PanelSectionRow>
      <PanelSectionRow>
        <SliderField
          label="Font size"
          value={options.font_size}
          min={16}
          max={32}
          step={1}
          showValue
          onChange={(value) => update({ font_size: value })}
        />
      </PanelSectionRow>
    </PanelSection>
  );
}

export default definePlugin(() => {
  return {
    name: "Simple HUD",
    titleView: <>Simple HUD</>,
    content: <Content />,
    icon: <FaClock />,
    onDismount() {
      console.log("Unloading Simple HUD");
    },
  };
});
