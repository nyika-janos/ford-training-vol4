const vars = dataform.projectConfig.vars;
if (!/^[a-z][a-z0-9]{0,15}$/.test(vars.username)) throw Error("Invalid username.");
if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(vars.report_month)) throw Error("Invalid report_month.");
if (!/^[0-9a-f]{64}$/.test(vars.input_version)) throw Error("Invalid input_version.");

const name = label => "vol4_" + label + "_" + vars.username;
module.exports = {
  name,
  month: "DATE '" + vars.report_month + "-01'",
  version: "'" + vars.input_version + "'"
};
