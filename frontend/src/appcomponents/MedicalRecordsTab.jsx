import React, { useEffect, useState } from "react";
import {
  Box,
  Grid,
  TextField,
  Checkbox,
  FormControlLabel,
  IconButton,
  Button,
  Autocomplete,
  Paper,
  Radio,
  RadioGroup,
  FormControl,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableRow,
  TableHead,
  CircularProgress,
  Typography,
  Paper as MuiPaper,
  Card,
  CardActions,
  CardContent
} from "@mui/material";
import DeleteIcon from "@mui/icons-material/Delete";
import AddIcon from "@mui/icons-material/Add";

export default function MedicalReportsTab({ appointment_row }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    console.log(appointment_row, "---------------------");
    if (!appointment_row?.id) return;
    // API call can go here
  }, [appointment_row]);

  if (loading) return <CircularProgress />;
  if (error) return <Typography color="error">{error}</Typography>;

  const medicineOptions = ["Paracetamol", "Amoxicillin", "Ibuprofen", "Vitamin C"];

  // ✅ Corrected: Start with 5 rows (not nested array)
  const [rows, setRows] = useState(
    Array.from({ length: 5 }, () => ({
      name: "",
      timing: "",
      morning: false,
      afternoon: false,
      night: false,
    }))
  );

  const [open, setOpen] = useState(false);

  const handleChange = (index, field, value) => {
    const updated = [...rows];
    updated[index][field] = value;
    setRows(updated);
  };

  const handleAddRow = () => {
    setRows([
      ...rows,
      { name: "", timing: "", morning: false, afternoon: false, night: false },
    ]);
  };

  const handleDeleteRow = (index) => {
    if (rows.length === 1) return; // prevent deleting last row
    setRows(rows.filter((_, i) => i !== index));
  };

  const handleOpenSummary = () => setOpen(true);
  const handleClose = () => setOpen(false);

  const handleSubmit = () => {
    console.log("Final data:", rows);
    setOpen(false);
    // API call to submit data can go here
  };

  return (
    <Box sx={{ p: 2 }}>
      <Card>
        <CardContent>
      {rows.map((row, index) => (
        <Paper key={index} sx={{ p: 2, mb: 2 }}>
          <Grid container spacing={2} alignItems="center">
            {/* Name (autocomplete) */}
            <Grid item size={{xs:12, md:4, sm:6}}>
              <Autocomplete
                fullWidth
                freeSolo
                options={medicineOptions}
                value={row.name}
                onChange={(_, newValue) => handleChange(index, "name", newValue)}
                onInputChange={(_, newValue) => handleChange(index, "name", newValue)}
                renderInput={(params) => <TextField {...params} label="Name" />}
              />
            </Grid>

            {/* Before / After (RadioGroup) */}
            <Grid item xs={12} md={3}>
              <FormControl>
                <RadioGroup
                  row
                  value={row.timing}
                  onChange={(e) => handleChange(index, "timing", e.target.value)}
                >
                  <FormControlLabel value="before" control={<Radio />} label="Before Food" />
                  <FormControlLabel value="after" control={<Radio />} label="After Food" />
                </RadioGroup>
              </FormControl>
            </Grid>

            {/* Morning */}
            <Grid item xs={12} sm={4} md={2}>
              <FormControlLabel
                control={
                  <Checkbox
                    checked={row.morning}
                    onChange={(e) => handleChange(index, "morning", e.target.checked)}
                  />
                }
                label="Morning"
              />
            </Grid>

            {/* Afternoon */}
            <Grid item xs={12} sm={4} md={2}>
              <FormControlLabel
                control={
                  <Checkbox
                    checked={row.afternoon}
                    onChange={(e) => handleChange(index, "afternoon", e.target.checked)}
                  />
                }
                label="Afternoon"
              />
            </Grid>

            {/* Night */}
            <Grid item xs={12} sm={4} md={1.5}>
              <FormControlLabel
                control={
                  <Checkbox
                    checked={row.night}
                    onChange={(e) => handleChange(index, "night", e.target.checked)}
                  />
                }
                label="Night"
              />
            </Grid>

            {/* Delete button */}
            <Grid item xs={12} md={0.5}>
              <IconButton
                color="error"
                onClick={() => handleDeleteRow(index)}
                disabled={rows.length === 1}
              >
                <DeleteIcon />
              </IconButton>
            </Grid>
          </Grid>
        </Paper>
      ))}
      </CardContent>
      <CardActions>
        {/* Buttons */}
      <Box gap={2}  sx={{ display: 'flex', justifyContent: 'flex-end' }}>
        <Button variant="outlined" startIcon={<AddIcon />} onClick={handleAddRow}>
          Add Row
        </Button>
        <Button variant="contained" onClick={handleOpenSummary}>
          Review & Submit
        </Button>
      </Box>
      </CardActions>
      </Card>
      {/* Summary Popup */}
      <Dialog open={open} onClose={handleClose} maxWidth="md" fullWidth>
        <DialogTitle>Review Your Entries</DialogTitle>
        <DialogContent>
          <TableContainer component={MuiPaper}>
            <Table>
              <TableHead>
                <TableRow>
                  <TableCell><b>Name</b></TableCell>
                  <TableCell><b>Timing</b></TableCell>
                  <TableCell><b>Morning</b></TableCell>
                  <TableCell><b>Afternoon</b></TableCell>
                  <TableCell><b>Night</b></TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {rows.map((row, i) => (
                  <TableRow key={i}>
                    <TableCell>{row.name || "-"}</TableCell>
                    <TableCell>
                      {row.timing === "before"
                        ? "Before Food"
                        : row.timing === "after"
                        ? "After Food"
                        : "-"}
                    </TableCell>
                    <TableCell align="center">{row.morning ? "✔️" : "—"}</TableCell>
                    <TableCell align="center">{row.afternoon ? "✔️" : "—"}</TableCell>
                    <TableCell align="center">{row.night ? "✔️" : "—"}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </TableContainer>
        </DialogContent>
        <DialogActions  sx={{ display: 'flex', justifyContent: 'flex-end' }}>
          <Button onClick={handleClose}>Cancel</Button>
          <Button variant="contained" onClick={handleSubmit}>
            Confirm & Submit
          </Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
