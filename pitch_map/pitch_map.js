/*
 * PitchMap - a custom Dash component written in plain React + D3 (v7).
 *
 * It draws a football pitch and places one circle per playing position at
 * the spot where that position plays. Circle AREA = number of players in the
 * current filter; circle COLOR = average overall rating of those players.
 * Hover shows a tooltip, click selects a position and sends it back to Dash
 * through setProps({selectedPosition}) so the other charts can filter.
 *
 * No build step is needed: Dash already exposes React on window, and d3 is
 * loaded from d3.min.js (listed before this file in pitch_map/__init__.py).
 */
(function () {
  "use strict";
  var React = window.React;

  // x = % of pitch length (own goal on the left, attacking to the right)
  // y = % of pitch width (left touchline at the top when attacking right)
  var POS = {
    GK: [5, 50],
    LB: [21, 14], CB: [19, 50], RB: [21, 86],
    LWB: [33, 10], RWB: [33, 90],
    CDM: [36, 50], CM: [50, 50],
    LM: [56, 14], RM: [56, 86], CAM: [65, 50],
    LW: [78, 18], RW: [78, 82], CF: [80, 50], ST: [91, 50]
  };

  var W = 680, H = 440, PAD = 14;        // drawing area for the pitch
  var LEG_H = 46;                         // legend strip under the pitch

  function draw(el, props) {
    var d3 = window.d3;
    if (!el || !d3) { return; }
    var data = (props.data || []).filter(function (d) { return POS[d.pos]; });
    var selected = props.selectedPosition || null;

    var root = d3.select(el);
    root.selectAll("*").remove();
    root.style("position", "relative");

    var svg = root.append("svg")
      .attr("viewBox", "0 0 " + W + " " + (H + LEG_H))
      .attr("width", "100%")
      .attr("role", "img")
      .attr("aria-label", "Football pitch showing player count and average rating per position");

    // ---- pitch markings ---------------------------------------------------
    var px = d3.scaleLinear().domain([0, 100]).range([PAD, W - PAD]);
    var py = d3.scaleLinear().domain([0, 100]).range([PAD, H - PAD]);
    var g = svg.append("g");
    var line = "#ffffff", grass = "#2f7d4a", grass2 = "#348a52";

    // grass stripes
    for (var i = 0; i < 10; i++) {
      g.append("rect")
        .attr("x", px(i * 10)).attr("y", py(0))
        .attr("width", px(10) - px(0)).attr("height", py(100) - py(0))
        .attr("fill", i % 2 ? grass : grass2);
    }
    var mark = function (sel) {
      return sel.attr("fill", "none").attr("stroke", line)
        .attr("stroke-width", 1.6).attr("opacity", 0.75);
    };
    mark(g.append("rect").attr("x", px(0)).attr("y", py(0))
      .attr("width", px(100) - px(0)).attr("height", py(100) - py(0)));
    mark(g.append("line").attr("x1", px(50)).attr("x2", px(50))
      .attr("y1", py(0)).attr("y2", py(100)));
    mark(g.append("circle").attr("cx", px(50)).attr("cy", py(50))
      .attr("r", (py(100) - py(0)) * 0.13));
    // penalty boxes and goal boxes
    [[0, 16], [100 - 16, 16], [0, 5.5], [100 - 5.5, 5.5]].forEach(function (b, k) {
      var hgt = k < 2 ? 60 : 27;
      mark(g.append("rect").attr("x", px(b[0])).attr("y", py(50 - hgt / 2))
        .attr("width", px(b[1]) - px(0)).attr("height", py(hgt) - py(0)));
    });
    g.append("text").attr("x", px(97)).attr("y", py(3) + 10)
      .attr("text-anchor", "end").attr("fill", "#fff").attr("opacity", 0.8)
      .attr("font-size", 12).text("attacking direction →");

    if (!data.length) {
      g.append("text").attr("x", W / 2).attr("y", H / 2)
        .attr("text-anchor", "middle").attr("fill", "#fff").attr("font-size", 16)
        .text("No players match the current filters");
      return;
    }

    // ---- scales -------------------------------------------------------------
    var maxCount = d3.max(data, function (d) { return d.count; });
    var r = d3.scaleSqrt().domain([0, maxCount]).range([0, 38]);
    var ext = d3.extent(data, function (d) { return d.avg_overall; });
    if (ext[0] === ext[1]) { ext = [ext[0] - 1, ext[1] + 1]; }
    var color = d3.scaleSequential(d3.interpolateYlOrRd).domain(ext);

    // ---- tooltip --------------------------------------------------------------
    var tip = root.append("div").attr("class", "pitch-tip")
      .style("position", "absolute").style("pointer-events", "none")
      .style("background", "rgba(20,20,20,0.92)").style("color", "#fff")
      .style("padding", "6px 9px").style("border-radius", "6px")
      .style("font-size", "12px").style("line-height", "1.35")
      .style("opacity", 0);

    function fmt(v, digits) { return (v === null || v === undefined) ? "n/a" : d3.format("," + "." + digits + "f")(v); }

    // ---- position circles ---------------------------------------------------
    var nodes = g.selectAll("g.pos").data(data, function (d) { return d.pos; })
      .enter().append("g").attr("class", "pos")
      .attr("transform", function (d) { return "translate(" + px(POS[d.pos][0]) + "," + py(POS[d.pos][1]) + ")"; })
      .style("cursor", "pointer");

    nodes.append("circle")
      .attr("r", function (d) { return Math.max(r(d.count), 16); })
      .attr("fill", function (d) { return color(d.avg_overall); })
      .attr("stroke", function (d) { return d.pos === selected ? "#111" : "#fff"; })
      .attr("stroke-width", function (d) { return d.pos === selected ? 4 : 1.5; })
      .attr("opacity", function (d) { return (!selected || d.pos === selected) ? 0.95 : 0.35; });

    var ink = function (d) { return d3.hsl(color(d.avg_overall)).l < 0.45 ? "#fff" : "#111"; };
    nodes.append("text").attr("text-anchor", "middle").attr("dy", "-0.1em")
      .attr("font-size", function (d) { return r(d.count) < 18 ? 10 : 12; })
      .attr("font-weight", 700).attr("fill", ink)
      .attr("pointer-events", "none")
      .text(function (d) { return d.pos; });
    nodes.append("text").attr("text-anchor", "middle").attr("dy", "1.05em")
      .attr("font-size", function (d) { return r(d.count) < 18 ? 8.5 : 10; })
      .attr("fill", ink).attr("pointer-events", "none")
      .text(function (d) { return d3.format(",")(d.count); });

    nodes
      .on("mousemove", function (event, d) {
        var box = el.getBoundingClientRect();
        tip.style("opacity", 1)
          .style("left", (event.clientX - box.left + 12) + "px")
          .style("top", (event.clientY - box.top + 12) + "px")
          .html("<b>" + d.pos + "</b><br>Players: " + fmt(d.count, 0) +
                "<br>Avg overall: " + fmt(d.avg_overall, 1) +
                "<br>Median value: €" + fmt(d.median_value_m, 2) + "M" +
                "<br><i>click to filter</i>");
      })
      .on("mouseleave", function () { tip.style("opacity", 0); })
      .on("click", function (event, d) {
        if (props.setProps) {
          props.setProps({ selectedPosition: d.pos === selected ? null : d.pos });
        }
      });

    // ---- legend ---------------------------------------------------------------
    var lg = svg.append("g").attr("transform", "translate(" + PAD + "," + (H + 8) + ")");
    var gradId = "pitchGrad" + (props.id || "");
    var grad = svg.append("defs").append("linearGradient").attr("id", gradId);
    d3.range(0, 1.01, 0.1).forEach(function (t) {
      grad.append("stop").attr("offset", (t * 100) + "%")
        .attr("stop-color", color(ext[0] + t * (ext[1] - ext[0])));
    });
    lg.append("text").attr("y", 12).attr("font-size", 12).attr("fill", "#333")
      .text("Avg overall");
    lg.append("rect").attr("x", 78).attr("y", 2).attr("width", 160).attr("height", 12)
      .attr("fill", "url(#" + gradId + ")");
    lg.append("text").attr("x", 78).attr("y", 28).attr("font-size", 11).attr("fill", "#333")
      .text(fmt(ext[0], 1));
    lg.append("text").attr("x", 238).attr("y", 28).attr("text-anchor", "end")
      .attr("font-size", 11).attr("fill", "#333").text(fmt(ext[1], 1));
    lg.append("text").attr("x", 270).attr("y", 12).attr("font-size", 12).attr("fill", "#333")
      .text("Circle area = number of players (max " + d3.format(",")(maxCount) + ")");
  }

  function PitchMap(props) {
    var ref = React.useRef(null);
    React.useEffect(function () {
      draw(ref.current, props);
    }, [props.data, props.selectedPosition]);
    return React.createElement("div", {
      id: props.id,
      ref: ref,
      className: props.className,
      style: props.style
    });
  }
  PitchMap.defaultProps = { data: [], selectedPosition: null };

  window.pitch_map = { PitchMap: PitchMap };
})();
