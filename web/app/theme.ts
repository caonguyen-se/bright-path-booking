import { createTheme } from "@mantine/core";

// How Mantine's buttons, dropdowns and fields look. Its primary colour is also
// the page's one accent colour (--accent in globals.css).
export const theme = createTheme({
  primaryColor: "indigo",
  primaryShade: 7,
  black: "#111827", // the same ink as the page
  fontFamily: "var(--font-sans), system-ui, sans-serif",
  defaultRadius: "md",
});
