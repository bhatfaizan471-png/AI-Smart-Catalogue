import React, { useEffect } from "react";
import ReactDOM from "react-dom/client";
import { Streamlit, withStreamlitConnection, ComponentProps } from "streamlit-component-lib";
import { FilterWheel } from "./FilterWheel";
import "./index.css";

interface StreamlitArgs {
  filters?: string[];
  selectedFilter?: string;
  icons?: Record<string, string>;
  label?: string;
  darkMode?: boolean;
  isLoading?: boolean;
}

const StreamlitFilterWheel: React.FC<ComponentProps> = ({ args, theme }) => {
  const typedArgs = (args || {}) as StreamlitArgs;
  const filters = typedArgs.filters || [];
  const selectedFilter = typedArgs.selectedFilter || filters[0] || "";
  const isDark = typedArgs.darkMode ?? theme?.base === "dark";

  useEffect(() => {
    Streamlit.setFrameHeight(435);
  }, [filters.length]);

  return (
    <div className="w-full p-1">
      <FilterWheel
        filters={filters}
        selectedFilter={selectedFilter}
        icons={typedArgs.icons}
        onFilterChange={(next) => Streamlit.setComponentValue(next)}
        isLoading={typedArgs.isLoading}
        darkMode={isDark}
        label={typedArgs.label || "Adjustments"}
      />
    </div>
  );
};

const ConnectedFilterWheel = withStreamlitConnection(StreamlitFilterWheel);

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ConnectedFilterWheel />
  </React.StrictMode>
);
