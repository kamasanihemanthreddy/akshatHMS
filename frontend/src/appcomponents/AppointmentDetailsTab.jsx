import React from 'react';
import { Box, Card, CardContent, Table, TableBody, TableCell, TableContainer, 
    TableHead, 
    TableRow, Typography,List,ListItem,  
    Grid,Paper,
    Tab} from '@mui/material';

function AppointmentDetailsTab({row}){
    return (
        <>
        <Grid container spacing={2}>
            <Grid size={{ xs: 12, md: 12, sm:6}}>
                <Card>
                    <TableContainer component={Paper}>
                    <Table aria-label="appointment details table">
                        <TableBody >
                            {row && Object.entries(row).map(([key, value]) => (
                                <TableRow key={key} sx={{
                                    "& td": {
                                        border: "1px solid rgba(224, 224, 224, 1)",
                                    },
                                    }}>
                                    <TableCell component="th" scope="row" sx={{ fontWeight: "bold", width: "30%" }}>
                                        {key.replace(/_/g, ' ')}
                                    </TableCell>
                                    <TableCell align="left">{value !== null ? value.toString() : 'N/A'}</TableCell>
                                </TableRow>
                            ))}
                        </TableBody> 
                    </Table>
                    </TableContainer>
                </Card>
            </Grid>
        </Grid>       
        </>
    )
}

export default AppointmentDetailsTab;

//  

//             <Box sx={{ p: 2 }}>
//             {Object.entries(row).map(([key, value]) => (
//             <Typography key={key} variant="body1" sx={{ mb: 1 }}>
//                 <strong>{key}:</strong> {value}
//             </Typography>
//             ))}
//         </Box>:"No Patient Details selected"
//             }